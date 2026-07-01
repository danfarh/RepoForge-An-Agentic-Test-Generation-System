from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from src.core.models import GenerationResult, ScanResult


@dataclass
class AppState:
    workspace_root: Path | None = None
    scan_result: ScanResult | None = None
    generation_result: GenerationResult | None = None
    warnings: list[str] = field(default_factory=list)
