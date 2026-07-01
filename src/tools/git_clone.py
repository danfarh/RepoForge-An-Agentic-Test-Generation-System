from __future__ import annotations

import os
import subprocess
from pathlib import Path

from src.config import settings
from src.security.guards import SafePathTool


class GitCloneTool:
    def __init__(self, safe_paths: SafePathTool | None = None, allowed_hosts: tuple[str, ...] | None = None) -> None:
        self.safe_paths = safe_paths or SafePathTool()
        self.allowed_hosts = allowed_hosts or settings.allowed_hosts

    def clone(self, repo_url: str, workspace: str | Path, branch: str | None = None) -> Path:
        safe_url = self.safe_paths.validate_https_repo_url(repo_url, self.allowed_hosts)
        workspace_path = Path(workspace).resolve()
        workspace_path.mkdir(parents=True, exist_ok=True)
        repo_path = self.safe_paths.safe_join(workspace_path, "repo")
        if repo_path.exists():
            raise FileExistsError(f"Repository path already exists: {repo_path}")

        cmd = ["git", "clone", "--depth", "1"]
        if branch:
            cmd.extend(["--branch", branch])
        cmd.extend([safe_url, str(repo_path)])

        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GIT_ASKPASS"] = "echo"
        result = subprocess.run(
            cmd,
            cwd=str(workspace_path),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=120,
            check=False,
        )
        if result.returncode != 0:
            stderr = result.stderr[-2000:].strip()
            raise RuntimeError(f"Git clone failed: {stderr}")
        return repo_path
