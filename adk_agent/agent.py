from __future__ import annotations

CAPSTONE_AGENT_DESCRIPTION = """
Agentic Repo Test Generator capstone agent.

This optional ADK-style manifest describes an agent that scans public Python repositories,
indexes API code in Chroma, retrieves selected context, and generates safe Pytest unit or
user-scenario tests with Gemini when available.
"""

try:  # pragma: no cover - optional runtime dependency
    from google.adk.agents import Agent

    root_agent = Agent(
        name="agentic_repo_test_generator",
        model="gemini-2.5-flash",
        description=CAPSTONE_AGENT_DESCRIPTION,
        instruction=(
            "Coordinate repository API test generation. Do not execute generated tests unless "
            "the user explicitly opts in. Enforce HTTPS repository validation and generated test security rules."
        ),
    )
except Exception:
    root_agent = {
        "name": "agentic_repo_test_generator",
        "description": CAPSTONE_AGENT_DESCRIPTION,
        "instruction": "Scan repositories, retrieve Chroma context, and generate safe Pytest files.",
    }
