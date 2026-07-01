from __future__ import annotations

from pathlib import Path

from src.agents.api_discovery_agent import ApiDiscoveryAgent
from src.agents.code_context_agent import CodeContextAgent
from src.agents.repo_analyzer_agent import RepoAnalyzerAgent


def test_code_extraction_includes_imports_models_and_redacts_secrets(tmp_path: Path):
    app_file = tmp_path / "app.py"
    app_file.write_text(
        'from fastapi import FastAPI\n'
        'from pydantic import BaseModel\n\n'
        'API_KEY = "AIzaabcdefghijklmnopqrstuvwxyz1234567890"\n'
        'app = FastAPI()\n\n'
        'class LoginRequest(BaseModel):\n'
        '    email: str\n'
        '    password: str\n\n'
        '@app.post("/login")\n'
        'def login(payload: LoginRequest):\n'
        '    """Login route."""\n'
        '    return {"ok": True, "key": API_KEY}\n',
        encoding="utf-8",
    )
    parsed = RepoAnalyzerAgent().analyze(tmp_path, max_files=10)
    targets = ApiDiscoveryAgent().discover(parsed)
    login_target = next(target for target in targets if target.display_name == "POST /login")
    chunks = CodeContextAgent().build_chunks([login_target], parsed)
    assert len(chunks) == 1
    content = chunks[0].content
    assert "from fastapi import FastAPI" in content
    assert "class LoginRequest" in content
    assert "def login" in content
    assert "AIza" not in content
    assert "[REDACTED" in content
