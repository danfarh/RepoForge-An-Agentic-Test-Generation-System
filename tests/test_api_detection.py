from __future__ import annotations

from pathlib import Path

from src.agents.api_discovery_agent import ApiDiscoveryAgent
from src.agents.repo_analyzer_agent import RepoAnalyzerAgent


def test_fastapi_route_detection(tmp_path: Path):
    app_file = tmp_path / "app.py"
    app_file.write_text(
        'from fastapi import FastAPI, APIRouter\n'
        'from pydantic import BaseModel\n\n'
        'app = FastAPI()\n'
        'router = APIRouter()\n\n'
        'class LoginRequest(BaseModel):\n'
        '    email: str\n'
        '    password: str\n\n'
        '@app.post("/login")\n'
        'def login(payload: LoginRequest):\n'
        '    return {"ok": True}\n\n'
        '@router.get("/me")\n'
        'def current_user():\n'
        '    return {"id": 1}\n\n'
        'class UserService:\n'
        '    def create_user(self, email: str):\n'
        '        return email\n',
        encoding="utf-8",
    )
    parsed = RepoAnalyzerAgent().analyze(tmp_path, max_files=10)
    targets = ApiDiscoveryAgent().discover(parsed)
    display_names = {target.display_name for target in targets}
    assert "POST /login" in display_names
    assert "GET /me" in display_names
    assert any(target.kind == "method" and target.qualname == "UserService.create_user" for target in targets)
