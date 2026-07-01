from __future__ import annotations

from pathlib import Path

from src.core.models import CodeChunk
from src.tools.chroma_store import ChromaVectorStoreTool


class VectorIndexAgent:
    role = "Persist redacted API code chunks into Chroma and search them with Google or fallback embeddings."

    @staticmethod
    def build_index(chunks: list[CodeChunk], persist_path: str | Path) -> int:
        """Create a fresh Chroma index and return the number of chunks added.

        Do not call collection.count() after add(). In some local Chroma/SQLite
        environments, the count call can block after a successful write, which
        makes the Shiny scan button keep spinning even though INDEX_PROGRESS.json
        already says indexing is done. add_chunks() already knows exactly how
        many chunks were persisted, so returning that value is safer and faster.
        """
        store = ChromaVectorStoreTool(persist_path=persist_path)
        store.reset()
        return store.add_chunks(chunks)

    @staticmethod
    def search(
            persist_path: str | Path,
            query: str,
            selected_api_ids: list[str],
            top_k: int = 6,
    ) -> list[CodeChunk]:
        store = ChromaVectorStoreTool(persist_path=persist_path)
        return store.search(
            query=query,
            selected_api_ids=selected_api_ids,
            top_k=top_k,
        )
