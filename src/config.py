from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

# Load .env from the active project directory before settings are read.
load_dotenv(find_dotenv(usecwd=True), override=False)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    allowed_hosts: tuple[str, ...] = ("github.com", "gitlab.com", "bitbucket.org")

    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    google_embedding_model: str = os.getenv("GOOGLE_EMBEDDING_MODEL", "gemini-embedding-001")

    # Use local embeddings for Chroma/RAG by default to avoid exhausting Gemini quota
    # during repository scans. Test generation still requires Gemini by default.
    embedding_provider: str = os.getenv("EMBEDDING_PROVIDER", "local").strip().lower()
    require_gemini_for_generation: bool = _env_bool("REQUIRE_GEMINI_FOR_GENERATION", True)

    chroma_collection: str = "repo_api_context"

    max_context_chars: int = int(os.getenv("MAX_CONTEXT_CHARS", "8000"))
    chroma_add_batch_size: int = int(os.getenv("CHROMA_ADD_BATCH_SIZE", "32"))
    google_embedding_timeout_ms: int = int(os.getenv("GOOGLE_EMBEDDING_TIMEOUT_MS", "60000"))
    gemini_generation_retries: int = int(os.getenv("GEMINI_GENERATION_RETRIES", "4"))

    @property
    def workspace_root(self) -> Path:
        raw = os.getenv("REPO_TEST_AGENT_WORKSPACE_ROOT", "workspace")
        return Path(raw).expanduser().resolve()

    @property
    def google_api_key(self) -> str | None:
        key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        return key.strip() if key and key.strip() else None


settings = Settings()
