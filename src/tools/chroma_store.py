from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from src.config import settings
from src.core.models import CodeChunk
from src.tools.embeddings import build_embedding_tool


class ChromaVectorStoreTool:
    def __init__(
        self,
        persist_path: str | Path,
        collection_name: str | None = None,
        embedding_tool: Any | None = None,
    ) -> None:
        self.persist_path = Path(persist_path).expanduser().resolve()
        self.embedding_tool = embedding_tool or build_embedding_tool()

        provider = self._provider_name()
        dimension = self._embedding_dimension()
        self.collection_name = collection_name or f"{settings.chroma_collection}_{provider}_{dimension}"

        try:
            import chromadb  # type: ignore
        except Exception as exc:
            raise RuntimeError(
                "chromadb is required. Install dependencies with: pip install -e \".[dev]\""
            ) from exc

        self.persist_path.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(self.persist_path))
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={
                "embedding_provider": provider,
                "embedding_dimension": dimension,
            },
        )

    def reset(self) -> None:
        try:
            self.client.delete_collection(self.collection_name)
        except Exception:
            pass

        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={
                "embedding_provider": self._provider_name(),
                "embedding_dimension": self._embedding_dimension(),
            },
        )

    def add_chunks(self, chunks: list[CodeChunk]) -> int:
        if not chunks:
            self._write_index_progress(total=0, indexed=0, done=True)
            return 0

        unique_chunks = self._ensure_unique_ids(chunks)
        total = len(unique_chunks)
        indexed = 0
        batch_size = max(1, int(settings.chroma_add_batch_size))

        self._write_index_progress(total=total, indexed=0, done=False)

        for batch in self._batches(unique_chunks, batch_size):
            docs = [chunk.content for chunk in batch]

            try:
                embeddings = self.embedding_tool.embed_documents(docs)
            except Exception as exc:
                self._write_embedding_error(exc)
                raise RuntimeError(
                    f"{self._provider_name()} embedding failed while ChromaDB indexing was running. "
                    "Check EMBEDDING_PROVIDER, API key/quota if using Google embeddings, "
                    "and the EMBEDDING_ERROR.txt file in the Chroma workspace."
                ) from exc

            self._validate_embedding_batch(embeddings, expected_count=len(batch))

            self.collection.add(
                ids=[chunk.id for chunk in batch],
                documents=docs,
                metadatas=[self._clean_metadata(chunk.metadata) for chunk in batch],
                embeddings=embeddings,
            )

            indexed += len(batch)
            self._write_index_progress(total=total, indexed=indexed, done=False)

        self._write_index_progress(total=total, indexed=indexed, done=True)
        return indexed

    def search(
        self,
        query: str,
        selected_api_ids: list[str] | None = None,
        top_k: int = 6,
    ) -> list[CodeChunk]:
        selected_api_ids = selected_api_ids or []
        query = query.strip() or " ".join(selected_api_ids) or "repository API test generation"

        where = None
        if selected_api_ids:
            where = (
                {"api_id": selected_api_ids[0]}
                if len(selected_api_ids) == 1
                else {"api_id": {"$in": selected_api_ids}}
            )

        try:
            query_embedding = self.embedding_tool.embed_text(query)
        except Exception as exc:
            self._write_embedding_error(exc)
            raise RuntimeError(
                f"{self._provider_name()} embedding failed during RAG retrieval. "
                "Check EMBEDDING_PROVIDER and the EMBEDDING_ERROR.txt file in the Chroma workspace."
            ) from exc

        self._validate_single_embedding(query_embedding)

        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=max(1, top_k),
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        documents = result.get("documents", [[]])[0] if result else []
        metadatas = result.get("metadatas", [[]])[0] if result else []
        ids = result.get("ids", [[]])[0] if result else []

        chunks: list[CodeChunk] = []
        for idx, doc in enumerate(documents):
            metadata = metadatas[idx] or {}
            chunks.append(
                CodeChunk(
                    id=ids[idx] if idx < len(ids) else f"result-{idx}",
                    api_id=str(metadata.get("api_id", "")),
                    content=doc,
                    metadata=dict(metadata),
                )
            )
        return chunks

    def count(self) -> int:
        return int(self.collection.count())

    def _write_embedding_error(self, exc: Exception) -> None:
        error_path = self.persist_path / "EMBEDDING_ERROR.txt"
        error_path.write_text(
            f"{self._provider_name()} embedding failed.\n"
            f"Reason: {exc.__class__.__name__}: {exc}\n",
            encoding="utf-8",
        )

    def _write_index_progress(self, total: int, indexed: int, done: bool) -> None:
        progress_path = self.persist_path / "INDEX_PROGRESS.json"
        progress_path.write_text(
            json.dumps(
                {
                    "total_chunks": total,
                    "indexed_chunks": indexed,
                    "embedding_provider": self._provider_name(),
                    "embedding_dimension": self._embedding_dimension(),
                    "collection_name": self.collection_name,
                    "done": done,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def _validate_embedding_batch(self, embeddings: list[list[float]], expected_count: int) -> None:
        if len(embeddings) != expected_count:
            raise RuntimeError(f"Expected {expected_count} embeddings, got {len(embeddings)}.")
        for embedding in embeddings:
            self._validate_single_embedding(embedding)

    def _validate_single_embedding(self, embedding: list[float]) -> None:
        expected_dimension = self._embedding_dimension()
        if len(embedding) != expected_dimension:
            raise RuntimeError(
                f"Embedding dimension mismatch. Expected {expected_dimension}, got {len(embedding)}. "
                "Delete old workspace/chroma data and scan again using one embedding provider."
            )

    def _provider_name(self) -> str:
        return str(
            getattr(self.embedding_tool, "provider_name", self.embedding_tool.__class__.__name__)
        ).replace("-", "_")

    def _embedding_dimension(self) -> int:
        dimension = getattr(self.embedding_tool, "dimension", None)
        if not dimension:
            raise RuntimeError("Embedding tool must expose a fixed `dimension` attribute.")
        return int(dimension)

    @staticmethod
    def _batches(items: list[CodeChunk], batch_size: int) -> Iterable[list[CodeChunk]]:
        for start in range(0, len(items), batch_size):
            yield items[start : start + batch_size]

    @staticmethod
    def _ensure_unique_ids(chunks: list[CodeChunk]) -> list[CodeChunk]:
        seen: dict[str, int] = {}
        result: list[CodeChunk] = []
        for chunk in chunks:
            count = seen.get(chunk.id, 0)
            seen[chunk.id] = count + 1
            if count == 0:
                result.append(chunk)
                continue
            result.append(
                CodeChunk(
                    id=f"{chunk.id}-{count}",
                    api_id=chunk.api_id,
                    content=chunk.content,
                    metadata=dict(chunk.metadata),
                )
            )
        return result

    @staticmethod
    def _clean_metadata(metadata: dict[str, Any]) -> dict[str, str | int | float | bool]:
        clean: dict[str, str | int | float | bool] = {}
        for key, value in metadata.items():
            if value is None:
                clean[key] = ""
            elif isinstance(value, (str, int, float, bool)):
                clean[key] = value
            else:
                clean[key] = str(value)
        return clean
