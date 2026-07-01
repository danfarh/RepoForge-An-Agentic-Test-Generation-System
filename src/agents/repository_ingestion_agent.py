from __future__ import annotations

import tempfile
from pathlib import Path

from src.config import settings
from src.tools.git_clone import GitCloneTool


class RepositoryIngestionAgent:
    role = "Validate HTTPS repository URLs, restrict hosts, and clone public repositories into temporary workspaces."

    def __init__(self, clone_tool: GitCloneTool | None = None) -> None:
        self.clone_tool = clone_tool or GitCloneTool()

    def ingest(
        self,
        repo_url: str,
        branch: str | None = None,
        workspace_parent: str | Path | None = None,
    ) -> tuple[Path, Path]:
        if not repo_url.strip():
            raise ValueError("Repository URL is required.")

        parent = (
            Path(workspace_parent).expanduser().resolve()
            if workspace_parent
            else settings.workspace_root
        )
        parent.mkdir(parents=True, exist_ok=True)

        workspace = Path(
            tempfile.mkdtemp(
                prefix="agentic_repo_test_",
                dir=str(parent),
            )
        ).resolve()
        repo_path = self.clone_tool.clone(repo_url=repo_url, workspace=workspace, branch=branch)
        return workspace, repo_path
