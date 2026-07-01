from __future__ import annotations

import re

from src.core.models import ApiTarget, GeneratedFile


def _safe_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", value).strip("_").lower()
    return cleaned or "scenario"


def generate_fallback_scenario_tests(targets: list[ApiTarget], chat_request: str = "") -> list[GeneratedFile]:
    if not targets:
        content = (
            '"""Fallback user-scenario test scaffold.\n\n'
            'No endpoint target was selected. Select a FastAPI/Flask endpoint to generate a more specific scenario.\n'
            '"""\n\n'
            'import pytest\n\n\n'
            '@pytest.mark.scenario\n'
            'def test_user_scenario_placeholder():\n'
            '    pytest.skip("TODO: Select an endpoint and configure an app TestClient import.")\n'
        )
        return [GeneratedFile(path="generated_tests/test_scenario_placeholder.py", content=content)]

    blocks: list[str] = [
        '"""Generated fallback user scenario tests.\n\nConfigure APP_IMPORT_PATH before running against the target application.\n"""',
        "",
        "import importlib",
        "",
        "import pytest",
        "",
        "try:",
        "    from fastapi.testclient import TestClient",
        "except Exception:  # pragma: no cover - dependency may be unavailable in target repo",
        "    TestClient = None",
        "",
        "APP_IMPORT_PATH = 'TODO.module:app'",
        "",
        "",
        "def make_client():",
        "    if TestClient is None:",
        "        pytest.skip('fastapi TestClient is not installed')",
        "    if APP_IMPORT_PATH.startswith('TODO'):",
        "        pytest.skip('TODO: set APP_IMPORT_PATH to module:app before running scenario tests')",
        "    module_name, app_name = APP_IMPORT_PATH.split(':', 1)",
        "    app = getattr(importlib.import_module(module_name), app_name)",
        "    return TestClient(app)",
        "",
    ]
    for target in targets:
        method = (target.http_method or "GET").split("|")[0].lower()
        path = target.path or "/TODO-path"
        name = _safe_name(f"{method}_{path}_{target.qualname}")
        blocks.extend([
            "",
            "@pytest.mark.scenario",
            f"def test_{name}_successful_request():",
            "    client = make_client()",
            f"    response = client.{method}({path!r})",
            "    # TODO: replace with the expected success status and response body.",
            "    assert response.status_code < 500",
            "",
            "@pytest.mark.scenario",
            f"def test_{name}_validation_error():",
            "    client = make_client()",
            f"    response = client.{method}({path!r}, json={{}})",
            "    # TODO: adjust expected validation status for this endpoint.",
            "    assert response.status_code in {200, 201, 204, 400, 401, 403, 404, 422}",
        ])
        if "{" in path or "<" in path:
            blocks.extend([
                "",
                "@pytest.mark.scenario",
                f"def test_{name}_not_found_path_parameter():",
                "    client = make_client()",
                f"    response = client.{method}({path!r})",
                "    # TODO: replace placeholder path parameters before running.",
                "    assert response.status_code in {404, 422}",
            ])
    if chat_request:
        blocks.append(f"\n# User request: {chat_request}")
    return [GeneratedFile(path="generated_tests/test_user_scenarios.py", content="\n".join(blocks) + "\n")]
