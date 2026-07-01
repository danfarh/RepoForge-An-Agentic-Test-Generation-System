from __future__ import annotations

import json

from src.config import settings
from src.core.models import ApiTarget, GeneratedFile, RetrievalResult
from src.tools.gemini import GeminiGenerationTool


class UnitTestWriterAgent:
    role = "Generate safe Pytest unit tests for selected APIs using Gemini only."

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
                "Gemini unit test generation failed. No deterministic fallback was used because "
                "this project is configured to generate unit tests with LLM only. "
                f"Reason: {exc}"
            ) from exc

        files = [GeneratedFile(path=item["path"], content=item["content"]) for item in data.get("files", [])]
        if not files:
            raise RuntimeError("Gemini returned no unit test files.")

        return files, list(data.get("notes", []))

    def _prompt(self, targets: list[ApiTarget], retrieval: RetrievalResult, chat_request: str, plan: str) -> str:
        target_json = json.dumps([target.model_dump() for target in targets], indent=2)
        context = "\n\n---\n\n".join(chunk.content for chunk in retrieval.chunks)[: settings.max_context_chars]
        return f"""You are generating Pytest unit tests for a Python repository.

Return strict JSON only with this shape:
{{"files": [{{"path": "generated_tests/test_example.py", "content": "..."}}], "notes": ["..."]}}

Rules:
- Generate only Pytest files.
- The UI-selected generation mode is unit. Even if the user request mentions scenario, workflow, or user scenario, generate unit tests only.
- Paths must be generated_tests/test_*.py or generated_tests/conftest.py.
- Do not use os.system, shell=True, rm -rf, shutil.rmtree, real network calls, package installation commands, hardcoded secrets, path traversal, or writes outside generated_tests/.
- Unit tests must avoid real network and database calls. Use monkeypatch/mocks where needed.
- Include valid input, invalid input, missing input, and boundary cases where behavior is inferable.
- If behavior cannot be inferred, use safe skeleton tests with TODO comments.

Generation mode: unit

Selected API metadata:
{target_json}

Plan:
{plan}

User chat request:
{chat_request}

Retrieved Chroma context:
{context}
"""
