from __future__ import annotations

from src.agents.orchestrator_agent import OrchestratorAgent
from src.core.models import GenerationResult, ScanResult


def scan_repository(repo_url: str, branch: str | None = None, max_files: int = 200) -> ScanResult:
    return OrchestratorAgent().scan_repository(repo_url=repo_url, branch=branch, max_files=max_files)


def generate_tests_for_selection(scan_result: ScanResult, selected_api_ids: list[str], generation_mode: str,
                                 chat_request: str) -> GenerationResult:
    return OrchestratorAgent().generate_tests_for_selection(
        scan_result=scan_result,
        selected_api_ids=selected_api_ids,
        generation_mode=generation_mode,
        chat_request=chat_request,
    )
