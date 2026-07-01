from __future__ import annotations

import hashlib
import math
from typing import Iterable, Protocol

from src.config import settings


class EmbeddingTool(Protocol):
    provider_name: str
    dimension: int

    def embed_documents(self, texts: Iterable[str]) -> list[list[float]]: ...

    def embed_text(self, text: str) -> list[float]: ...


class LocalFallbackEmbeddingTool:
    """Deterministic local embedding for ChromaDB/RAG scans.

    This avoids using Gemini quota during repository scans. It is deterministic,
    offline, and safe for basic semantic-ish retrieval. Gemini is still required
    for actual unit/scenario test generation when REQUIRE_GEMINI_FOR_GENERATION=true.
    """

    provider_name = "local"
    dimension = 384

    def embed_documents(self, texts: Iterable[str]) -> list[list[float]]:
        return [self.embed_text(text) for text in texts]

    def embed_text(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        tokens = (text or " ").lower().replace("/", " ").replace(".", " ").split()

        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign

        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class GoogleEmbeddingTool:
    """Google/Gemini embedding tool for users who explicitly choose Google embeddings."""

    provider_name = "google"
    dimension = 3072

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or settings.google_api_key
        self.model = model or settings.google_embedding_model

        if not self.api_key:
            raise ValueError(
                "Google embedding requires GEMINI_API_KEY or GOOGLE_API_KEY. "
                "Set one of them in your .env file or use EMBEDDING_PROVIDER=local."
            )

        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore
        except Exception as exc:  # pragma: no cover
            raise RuntimeError("google-genai is not installed. Run: pip install -e \".[dev]\"") from exc

        try:  # pragma: no cover - depends on google-genai version
            http_options = types.HttpOptions(timeout=settings.google_embedding_timeout_ms)
            self.client = genai.Client(api_key=self.api_key, http_options=http_options)
        except Exception:  # pragma: no cover
            self.client = genai.Client(api_key=self.api_key)

    def embed_documents(self, texts: Iterable[str]) -> list[list[float]]:
        items = [text or " " for text in texts]
        if not items:
            return []

        response = self.client.models.embed_content(
            model=self.model,
            contents=items,
        )

        embeddings = getattr(response, "embeddings", None)
        if embeddings and len(embeddings) == len(items):
            vectors: list[list[float]] = []
            for embedding in embeddings:
                values = getattr(embedding, "values", None)
                if not values:
                    raise RuntimeError("Google embedding response contained an empty vector.")
                vector = [float(value) for value in values]
                self._validate_dimension(vector)
                vectors.append(vector)
            return vectors

        if len(items) == 1:
            return [self._extract_single_embedding(response)]

        raise RuntimeError(
            "Google embedding batch response did not contain the expected number of embeddings."
        )

    def embed_text(self, text: str) -> list[float]:
        response = self.client.models.embed_content(
            model=self.model,
            contents=text or " ",
        )
        return self._extract_single_embedding(response)

    def _extract_single_embedding(self, response: object) -> list[float]:
        embedding = getattr(response, "embedding", None)
        values = getattr(embedding, "values", None) if embedding else None
        if values:
            vector = [float(value) for value in values]
            self._validate_dimension(vector)
            return vector

        embeddings = getattr(response, "embeddings", None)
        if embeddings:
            values = getattr(embeddings[0], "values", None)
            if values:
                vector = [float(value) for value in values]
                self._validate_dimension(vector)
                return vector

        raise RuntimeError("Google embedding response did not contain embedding values.")

    def _validate_dimension(self, vector: list[float]) -> None:
        if len(vector) != self.dimension:
            raise RuntimeError(
                f"Google embedding dimension mismatch. Expected {self.dimension}, got {len(vector)}. "
                "Delete old workspace/chroma data and scan again, or set EMBEDDING_PROVIDER=local."
            )


def build_embedding_tool() -> EmbeddingTool:
    if settings.embedding_provider == "google":
        return GoogleEmbeddingTool()
    if settings.embedding_provider == "local":
        return LocalFallbackEmbeddingTool()
    raise ValueError("EMBEDDING_PROVIDER must be either 'local' or 'google'.")
