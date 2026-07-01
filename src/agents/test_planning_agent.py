from __future__ import annotations

from src.core.models import ApiTarget, GenerationMode, RetrievalResult


class TestPlanningAgent:
    role = "Create constrained unit or user-scenario test plans without destructive or external side effects."

    def build_plan(self, mode: GenerationMode, targets: list[ApiTarget], retrieval: RetrievalResult,
                   chat_request: str) -> str:
        selected = "\n".join(
            f"- {target.display_name} ({target.kind}) in {target.module}:{target.qualname}" for target in
            targets) or "- No explicit target selected"
        if mode == "unit":
            focus = "Generate Pytest unit tests. Focus on function/class behavior, valid inputs, invalid inputs, missing inputs, and boundary cases. Mock external dependencies. Avoid network and database calls."
        else:
            focus = "Generate Pytest user scenario tests. For FastAPI endpoints, prefer fastapi.testclient.TestClient when the app import path is clear. Include success, validation error, auth-related, and not-found scenarios when supported by context. Use TODO markers when uncertain."
        return f"""Test plan mode: {mode}

Selected targets:
{selected}

User request:
{chat_request or "N/A"}

Plan constraints:
{focus}

Retrieved chunks: {len(retrieval.chunks)}
"""
