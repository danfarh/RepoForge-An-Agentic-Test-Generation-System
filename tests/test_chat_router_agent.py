from __future__ import annotations

from src.agents.chat_router_agent import ChatRouterAgent
from src.core.models import ApiTarget


def _target() -> ApiTarget:
    return ApiTarget(
        id="login-api",
        kind="endpoint",
        framework="fastapi",
        http_method="POST",
        path="/login",
        module="app",
        qualname="login",
        file_path="app.py",
        line_start=1,
        line_end=10,
        signature="login(payload)",
        display_name="POST /login",
    )


def test_chat_router_does_not_override_unit_mode_when_chat_mentions_scenario():
    router = ChatRouterAgent()
    mode, query, selected = router.route(
        chat_request="Write a scenario for POST /login with wrong password",
        selected_api_ids=[],
        generation_mode="unit",
        targets=[_target()],
    )
    assert mode == "unit"
    assert selected == ["login-api"]
    assert "wrong password" in query


def test_chat_router_does_not_override_scenario_mode_when_chat_mentions_unit():
    router = ChatRouterAgent()
    mode, query, selected = router.route(
        chat_request="Write unit tests for POST /login",
        selected_api_ids=[],
        generation_mode="scenario",
        targets=[_target()],
    )
    assert mode == "scenario"
    assert selected == ["login-api"]
    assert "POST /login" in query
