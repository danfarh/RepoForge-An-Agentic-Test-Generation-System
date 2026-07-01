from __future__ import annotations

import json

from src.config import settings
from src.core.models import ApiTarget, GeneratedFile, RetrievalResult
from src.tools.gemini import GeminiGenerationTool


class ScenarioWriterAgent:
    role = "Generate safe Pytest user-scenario tests for API flows using Gemini only."

    def __init__(self, gemini: GeminiGenerationTool | None = None) -> None:
        self.gemini = gemini or GeminiGenerationTool()

    def write(
        self,
        targets: list[ApiTarget],
        retrieval: RetrievalResult,
        chat_request: str,
        plan: str,
    ) -> tuple[list[GeneratedFile], list[str]]:
        self.gemini.require_available()

        try:
            data = self.gemini.generate_json(self._prompt(targets, retrieval, chat_request, plan))
        except Exception as exc:
            raise RuntimeError(
                "Gemini scenario test generation failed. No deterministic fallback was used because "
                "this project is configured to generate scenario tests with LLM only. "
                f"Reason: {exc}"
            ) from exc

        files = [GeneratedFile(path=item["path"], content=item["content"]) for item in data.get("files", [])]
        if not files:
            raise RuntimeError("Gemini returned no scenario test files.")

        return files, list(data.get("notes", []))

    def _prompt(self, targets: list[ApiTarget], retrieval: RetrievalResult, chat_request: str, plan: str) -> str:
        target_json = json.dumps([target.model_dump() for target in targets], indent=2)
        context = "\n\n---\n\n".join(chunk.content for chunk in retrieval.chunks)[: settings.max_context_chars]
        return f"""You are generating Pytest user scenario tests for a Python API repository.

Return strict JSON only with this shape:
{{"files": [{{"path": "generated_tests/test_example.py", "content": "..."}}], "notes": ["..."]}}

Rules:
- Generate only Pytest files.
- The UI-selected generation mode is scenario. Even if the user request mentions unit tests, generate user scenario tests only.
- Paths must be generated_tests/test_*.py or generated_tests/conftest.py.
- For FastAPI endpoints, prefer: from fastapi.testclient import TestClient.
- For Django/DRF endpoints, prefer pytest-django style scaffolds only when imports are inferable; otherwise use clear TODOs for settings/app import.
- Include successful request, validation error, unauthorized/forbidden if auth is detected, and not found if path parameters exist.
- If app import path is unclear, generate a scaffold with a TODO import path.
- Do not use os.system, shell=True, rm -rf, shutil.rmtree, real network calls, package installation commands, hardcoded secrets, path traversal, or writes outside generated_tests/.

Generation mode: scenario

Selected API metadata:
{target_json}

Plan:
{plan}

User chat request:
{chat_request}

Retrieved Chroma context:
{context}
"""
