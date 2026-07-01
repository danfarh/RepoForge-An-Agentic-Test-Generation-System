from __future__ import annotations

import ast
import re

from src.core.models import GeneratedFile
from src.security.guards import SafePathTool


class PytestCodeValidatorTool:
    dangerous_patterns = [
        re.compile(r"\bos\.system\s*\("),
        re.compile(r"\bsubprocess\.[A-Za-z_]+\s*\([^\n]*shell\s*=\s*True"),
        re.compile(r"rm\s+-rf"),
        re.compile(r"\bshutil\.rmtree\s*\("),
        re.compile(r"\bpip\s+install\b"),
        re.compile(r"\bpoetry\s+add\b"),
        re.compile(r"\brequests\.(get|post|put|delete|patch)\s*\("),
        re.compile(r"\bhttpx\.(get|post|put|delete|patch)\s*\("),
        re.compile(r"\burllib\.request\b"),
        re.compile(r"\bsocket\.socket\s*\("),
        re.compile(r"AKIA[0-9A-Z]{16}"),
        re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),
        re.compile(r"ghp_[0-9A-Za-z]{20,}"),
    ]

    def __init__(self, safe_paths: SafePathTool | None = None) -> None:
        self.safe_paths = safe_paths or SafePathTool()

    def validate_file(self, generated_file: GeneratedFile) -> list[str]:
        errors: list[str] = []
        try:
            self.safe_paths.validate_generated_test_path(generated_file.path)
        except ValueError as exc:
            errors.append(str(exc))
        for pattern in self.dangerous_patterns:
            if pattern.search(generated_file.content):
                errors.append(f"Dangerous generated code matched pattern: {pattern.pattern}")
        if "../" in generated_file.content or "..\\" in generated_file.content:
            errors.append("Generated code contains path traversal segments.")
        try:
            ast.parse(generated_file.content)
        except SyntaxError as exc:
            errors.append(f"Generated Python syntax is invalid: {exc}")
        return errors

    def validate_files(self, files: list[GeneratedFile]) -> list[str]:
        errors: list[str] = []
        for file in files:
            errors.extend(self.validate_file(file))
        return errors
