from __future__ import annotations

from pathlib import Path

from src.agents.vector_index_agent import VectorIndexAgent
from src.core.models import RetrievalResult


class RetrievalAgent:
    role = "Combine selected API IDs, chat request, and generation mode to retrieve compact Chroma context."

    def __init__(self, vector_agent: VectorIndexAgent | None = None) -> None:
        self.vector_agent = vector_agent or VectorIndexAgent()

    def retrieve(self, chroma_path: str | Path, query: str, selected_api_ids: list[str],
                 top_k: int = 6) -> RetrievalResult:
        chunks = self.vector_agent.search(chroma_path, query=query, selected_api_ids=selected_api_ids, top_k=top_k)
        warnings: list[str] = []
        if not chunks:
            warnings.append("No code chunks were retrieved from Chroma for this request.")
        return RetrievalResult(query=query, chunks=chunks, warnings=warnings)
