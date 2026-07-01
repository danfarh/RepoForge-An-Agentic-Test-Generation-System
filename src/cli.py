from __future__ import annotations

import argparse
import json

from src.agents.orchestrator_agent import OrchestratorAgent


def main() -> None:
    parser = argparse.ArgumentParser(description="Agentic Repo Test Generator CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan", help="Clone and scan a public HTTPS repository")
    scan.add_argument("repo_url")
    scan.add_argument("--branch", default=None)
    scan.add_argument("--max-files", type=int, default=200)
    args = parser.parse_args()
    orchestrator = OrchestratorAgent()
    if args.command == "scan":
        result = orchestrator.scan_repository(args.repo_url, branch=args.branch, max_files=args.max_files)
        print(json.dumps(result.model_dump(), indent=2))
