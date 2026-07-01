from __future__ import annotations

from src.core.models import ApiTarget
from src.generation.fallback_scenario import generate_fallback_scenario_tests
from src.generation.fallback_unit import generate_fallback_unit_tests
from src.generation.validators import PytestCodeValidatorTool


def test_fallback_unit_generation_is_valid_and_safe():
    target = ApiTarget(
        id="api1",
        kind="function",
        module="services.user_service",
        qualname="create_user",
        file_path="services/user_service.py",
        line_start=1,
        line_end=5,
        signature="create_user(email: str)",
        display_name="function: create_user",
    )
    files = generate_fallback_unit_tests([target], [], "duplicate email")
    assert files[0].path.startswith("generated_tests/test_")
    assert not PytestCodeValidatorTool().validate_files(files)


def test_fallback_scenario_generation_is_valid_and_safe():
    target = ApiTarget(
        id="api1",
        kind="endpoint",
        framework="fastapi",
        http_method="POST",
        path="/login",
        module="app",
        qualname="login",
        file_path="app.py",
        line_start=1,
        line_end=5,
        signature="login(payload)",
        display_name="POST /login",
    )
    files = generate_fallback_scenario_tests([target], "wrong password")
    assert "TestClient" in files[0].content
    assert not PytestCodeValidatorTool().validate_files(files)
