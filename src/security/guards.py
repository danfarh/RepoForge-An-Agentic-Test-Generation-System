from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse


class SafePathTool:
    """Path and URL guardrails shared across ingestion and generation."""

    @staticmethod
    def validate_https_repo_url(repo_url: str, allowed_hosts: tuple[str, ...]) -> str:
        parsed = urlparse(repo_url.strip())
        if parsed.scheme != "https":
            raise ValueError("Only HTTPS repository URLs are allowed.")
        if not parsed.netloc:
            raise ValueError("Repository URL must include a host.")
        if parsed.username or parsed.password or "@" in parsed.netloc:
            raise ValueError("Repository URLs must not include username or password credentials.")
        host = (parsed.hostname or "").lower()
        if host not in allowed_hosts:
            allowed = ", ".join(allowed_hosts)
            raise ValueError(f"Repository host '{host}' is not allowed. Allowed hosts: {allowed}.")
        if ".." in Path(parsed.path).parts:
            raise ValueError("Repository URL path must not contain traversal segments.")
        return repo_url.strip()

    @staticmethod
    def safe_join(base: str | Path, *parts: str | Path) -> Path:
        base_path = Path(base).resolve()
        candidate = base_path.joinpath(*parts).resolve()
        if os.path.commonpath([str(base_path), str(candidate)]) != str(base_path):
            raise ValueError(f"Unsafe path escapes base directory: {candidate}")
        return candidate

    @staticmethod
    def ensure_relative_safe(relative_path: str | Path) -> str:
        path = Path(str(relative_path).replace("\\", "/"))
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"Unsafe relative path: {relative_path}")
        return path.as_posix()

    def validate_generated_test_path(self, relative_path: str) -> str:
        safe = self.ensure_relative_safe(relative_path)
        path = Path(safe)
        if not path.parts or path.parts[0] != "generated_tests":
            raise ValueError("Generated files must be under generated_tests/.")
        name = path.name
        if name != "conftest.py" and not (name.startswith("test_") and name.endswith(".py")):
            raise ValueError("Generated files must be named test_*.py or conftest.py.")
        return safe
