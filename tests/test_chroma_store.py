from __future__ import annotations

import importlib.util

import pytest

from src.core.models import CodeChunk
from src.tools.chroma_store import ChromaVectorStoreTool


class FakeGoogleEmbeddingTool:
    provider_name = "google_test"
    dimension = 3

    def embed_documents(self, texts):
        return [self.embed_text(text) for text in texts]

    def embed_text(self, text):
        value = float(len(text or " "))
        return [value, value + 1.0, value + 2.0]


@pytest.mark.skipif(importlib.util.find_spec("chromadb") is None, reason="chromadb is not installed")
def test_chroma_store_add_and_search(tmp_path):
    store = ChromaVectorStoreTool(
        tmp_path / "chroma",
        embedding_tool=FakeGoogleEmbeddingTool(),
    )
    store.reset()
    store.add_chunks([
        CodeChunk(
            id="chunk-1",
            api_id="api-1",
            content="POST /login validates password and returns token",
            metadata={"api_id": "api-1", "display_name": "POST /login", "kind": "endpoint"},
        )
    ])
    results = store.search("login password", selected_api_ids=["api-1"], top_k=1)
    assert results
    assert results[0].api_id == "api-1"
