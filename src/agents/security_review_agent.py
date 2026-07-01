from __future__ import annotations

from src.core.models import GeneratedFile
from src.generation.validators import PytestCodeValidatorTool


class SecurityReviewAgent:
    role = "Reject generated tests with dangerous commands, network calls, secrets, traversal, or invalid paths."

    def __init__(self, validator: PytestCodeValidatorTool | None = None) -> None:
        self.validator = validator or PytestCodeValidatorTool()

    def review(self, files: list[GeneratedFile]) -> list[str]:
        return self.validator.validate_files(files)
