from __future__ import annotations

from src.core.models import ApiTarget, CodeChunk
from src.tools.ast_parser import ParsedPythonFile
from src.tools.code_extractor import CodeExtractionTool


class CodeContextAgent:
    role = "Extract target source, decorators, imports, models, helper context, and redacted chunks for indexing."

    def __init__(self, extractor: CodeExtractionTool | None = None) -> None:
        self.extractor = extractor or CodeExtractionTool()

    def build_chunks(self, targets: list[ApiTarget], parsed_files: list[ParsedPythonFile]) -> list[CodeChunk]:
        return self.extractor.extract_for_targets(targets, parsed_files)
