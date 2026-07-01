from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

IGNORE_DIRS = {
    ".git", ".venv", "venv", "env", "node_modules", "dist", "build",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
}


@dataclass
class ParsedPythonFile:
    path: Path
    relative_path: str
    module: str
    source: str
    tree: ast.Module
    imports: list[ast.AST] = field(default_factory=list)


class PythonAstParserTool:
    def iter_python_files(self, repo_path: str | Path, max_files: int = 200) -> Iterable[Path]:
        repo = Path(repo_path)
        count = 0
        for path in sorted(repo.rglob("*.py")):
            if any(part in IGNORE_DIRS for part in path.parts):
                continue
            if count >= max_files:
                break
            count += 1
            yield path

    def parse_file(self, path: str | Path, repo_path: str | Path) -> ParsedPythonFile:
        file_path = Path(path)
        repo = Path(repo_path)
        source = file_path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source, filename=str(file_path))
        relative = file_path.relative_to(repo).as_posix()
        module = relative[:-3].replace("/", ".")
        if module.endswith(".__init__"):
            module = module[: -len(".__init__")]
        imports = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
        return ParsedPythonFile(file_path, relative, module, source, tree, imports)

    def parse_repository(self, repo_path: str | Path, max_files: int = 200) -> list[ParsedPythonFile]:
        parsed: list[ParsedPythonFile] = []
        for path in self.iter_python_files(repo_path, max_files=max_files):
            try:
                parsed.append(self.parse_file(path, repo_path))
            except (SyntaxError, UnicodeDecodeError):
                continue
        return parsed
