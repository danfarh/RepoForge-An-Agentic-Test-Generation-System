from __future__ import annotations

from src.core.models import ApiTarget
from src.tools.api_detector import ApiDiscoveryEngine, ApiRouteDetectorTool
from src.tools.ast_parser import ParsedPythonFile


class ApiDiscoveryAgent:
    role = "Detect FastAPI/Flask/DRF endpoints and public service functions, classes, and methods."

    def __init__(self, detector: ApiRouteDetectorTool | None = None) -> None:
        self.engine = ApiDiscoveryEngine(detector or ApiRouteDetectorTool())

    def discover(self, parsed_files: list[ParsedPythonFile]) -> list[ApiTarget]:
        return self.engine.discover(parsed_files)
