from __future__ import annotations

import os
import subprocess
from pathlib import Path

from src.security.guards import SafePathTool
from src.security.redact import SecretRedactionTool


class PytestRunnerTool:
    def __init__(self, safe_paths: SafePathTool | None = None, redactor: SecretRedactionTool | None = None) -> None:
        self.safe_paths = safe_paths or SafePathTool()
        self.redactor = redactor or SecretRedactionTool()

    def run_generated_tests(self, repo_path: str | Path, timeout: int = 60) -> str:
        repo = Path(repo_path).resolve()
        tests_dir = self.safe_paths.safe_join(repo, "generated_tests")
        if not tests_dir.exists():
            return "No generated_tests/ directory exists."
        env = os.environ.copy()
        env["PYTHONPATH"] = str(repo) + os.pathsep + env.get("PYTHONPATH", "")
        result = subprocess.run(
            ["python", "-m", "pytest", str(tests_dir)],
            cwd=str(repo),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
            check=False,
        )
        return self.redactor.redact(result.stdout[-12000:])
