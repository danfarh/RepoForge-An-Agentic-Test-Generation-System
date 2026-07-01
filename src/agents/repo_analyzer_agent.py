from __future__ import annotations

from pathlib import Path

from src.tools.ast_parser import ParsedPythonFile, PythonAstParserTool


class RepoAnalyzerAgent:
    role = "Walk repository files, ignore unsafe/generated directories, parse Python files, and expose AST metadata."

    def __init__(self, parser: PythonAstParserTool | None = None) -> None:
        self.parser = parser or PythonAstParserTool()

    def analyze(self, repo_path: str | Path, max_files: int = 200) -> list[ParsedPythonFile]:
        return self.parser.parse_repository(repo_path, max_files=max_files)
