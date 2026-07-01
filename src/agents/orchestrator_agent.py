from __future__ import annotations

import json

from src.agents.api_discovery_agent import ApiDiscoveryAgent
from src.agents.chat_router_agent import ChatRouterAgent
from src.agents.code_context_agent import CodeContextAgent
from src.agents.repo_analyzer_agent import RepoAnalyzerAgent
from src.agents.repository_ingestion_agent import RepositoryIngestionAgent
from src.agents.retrieval_agent import RetrievalAgent
from src.agents.scenario_writer_agent import ScenarioWriterAgent
from src.agents.security_review_agent import SecurityReviewAgent
from src.agents.test_planning_agent import TestPlanningAgent
from src.agents.unit_test_writer_agent import UnitTestWriterAgent
from src.agents.vector_index_agent import VectorIndexAgent
from src.core.models import AgentManifest, GenerationMode, GenerationResult, GeneratedFile, RepoSummary, ScanResult
from src.security.redact import SecretRedactionTool
from src.tools.ast_parser import PythonAstParserTool
from src.tools.pytest_runner import PytestRunnerTool
from src.tools.zip_exporter import ZipExporterTool


class OrchestratorAgent:
    role = "Coordinate repository scan, Chroma indexing, retrieval, generation, security review, ZIP export, and opt-in test execution."

    def __init__(self) -> None:
        self.ingestion = RepositoryIngestionAgent()
        self.analyzer = RepoAnalyzerAgent()
        self.discovery = ApiDiscoveryAgent()
        self.context = CodeContextAgent()
        self.vector_index = VectorIndexAgent()
        self.chat_router = ChatRouterAgent()
        self.retrieval = RetrievalAgent(self.vector_index)
        self.planner = TestPlanningAgent()
        self.unit_writer = UnitTestWriterAgent()
        self.scenario_writer = ScenarioWriterAgent()
        self.security = SecurityReviewAgent()
        self.zip_exporter = ZipExporterTool()
        self.pytest_runner = PytestRunnerTool()
        self.redactor = SecretRedactionTool()

    def scan_repository(self, repo_url: str, branch: str | None = None, max_files: int = 200) -> ScanResult:
        workspace, repo_path = self.ingestion.ingest(repo_url=repo_url, branch=branch)
        progress_path = workspace / "SCAN_PROGRESS.json"

        def write_progress(step: str, done: bool = False, **extra: object) -> None:
            payload = {
                "step": step,
                "done": done,
                "workspace": str(workspace),
                "repo_path": str(repo_path),
                **extra,
            }
            progress_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        write_progress("clone_complete")
        parser = PythonAstParserTool()
        total_py_seen = sum(1 for _ in parser.iter_python_files(repo_path, max_files=max_files + 1))
        write_progress("count_python_files_complete", total_py_seen=total_py_seen)
        parsed_files = self.analyzer.analyze(repo_path=repo_path, max_files=max_files)
        write_progress("analysis_complete", parsed_files=len(parsed_files))
        targets = self.discovery.discover(parsed_files)
        write_progress("discovery_complete", api_targets=len(targets))
        chunks = self.context.build_chunks(targets, parsed_files)
        write_progress("context_extraction_complete", chunks=len(chunks))
        chroma_path = workspace / "chroma"
        chroma_path.mkdir(parents=True, exist_ok=True)
        warnings: list[str] = []
        if total_py_seen > max_files:
            warnings.append(f"Repository contains more Python files than max_files={max_files}; scan was truncated.")
        if not chunks:
            warnings.append("No API code chunks were extracted, so ChromaDB was created but no documents were indexed.")
        chunks_indexed = self.vector_index.build_index(chunks, chroma_path)
        write_progress("chroma_index_complete", chunks_indexed=chunks_indexed)
        fallback_warning = chroma_path / "EMBEDDING_FALLBACK_WARNING.txt"
        if fallback_warning.exists():
            warnings.append(fallback_warning.read_text(encoding="utf-8").strip())
        if chunks_indexed != len(chunks):
            warnings.append(f"ChromaDB indexed {chunks_indexed} chunk(s), expected {len(chunks)}.")
        (chroma_path / "README_CHROMA_LOCATION.txt").write_text(
            "This directory is the workspace-specific ChromaDB persistent index for this repository scan.\n"
            "The application retrieves code chunks from this index during Generate Tests.\n"
            "If chromadb is installed, ChromaDB also creates chroma.sqlite3 and segment files here.\n",
            encoding="utf-8",
        )
        (chroma_path / "INDEX_STATUS.json").write_text(
            json.dumps(
                {
                    "repo_url": repo_url,
                    "repo_path": str(repo_path),
                    "chroma_path": str(chroma_path),
                    "api_targets_detected": len(targets),
                    "code_chunks_extracted": len(chunks),
                    "code_chunks_indexed": chunks_indexed,
                    "rag_uses_this_index": True,
                    "index_progress_file": str(chroma_path / "INDEX_PROGRESS.json"),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        summary = RepoSummary(
            repo_url=repo_url,
            branch=branch,
            repo_path=str(repo_path),
            files_scanned=len(parsed_files),
            python_files_scanned=len(parsed_files),
            api_count=len(targets),
            chunks_indexed=chunks_indexed,
            warnings=warnings,
        )
        result = ScanResult(
            workspace_path=str(workspace),
            repo_path=str(repo_path),
            repo_summary=summary.model_dump(),
            summary=summary,
            detected_apis=targets,
            chroma_index_path=str(chroma_path),
            warnings=warnings,
        )
        write_progress("scan_result_ready", done=True, api_targets=len(targets), chunks_indexed=chunks_indexed)
        return result

    def generate_tests_for_selection(self, scan_result: ScanResult, selected_api_ids: list[str], generation_mode: str,
                                     chat_request: str) -> GenerationResult:
        mode: GenerationMode = "scenario" if generation_mode == "scenario" else "unit"
        routed_mode, query, routed_selected = self.chat_router.route(
            chat_request=chat_request,
            selected_api_ids=selected_api_ids,
            generation_mode=mode,
            targets=scan_result.detected_apis,
        )
        selected_set = set(routed_selected)
        selected_targets = [target for target in scan_result.detected_apis if target.id in selected_set]
        if not selected_targets and scan_result.detected_apis:
            selected_targets = scan_result.detected_apis[: min(3, len(scan_result.detected_apis))]
            routed_selected = [target.id for target in selected_targets]
            query = query or " ".join(target.display_name for target in selected_targets)

        retrieval = self.retrieval.retrieve(
            chroma_path=scan_result.chroma_index_path,
            query=query,
            selected_api_ids=routed_selected,
            top_k=max(6, len(routed_selected) * 2 or 6),
        )
        plan = self.planner.build_plan(routed_mode, selected_targets, retrieval, chat_request)
        if routed_mode == "scenario":
            files, writer_notes = self.scenario_writer.write(selected_targets, retrieval, chat_request, plan)
        else:
            files, writer_notes = self.unit_writer.write(selected_targets, retrieval, chat_request, plan)

        validation_errors = self.security.review(files)
        warnings = list(retrieval.warnings)
        notes: list[str] = []
        for item in writer_notes:
            if item.lower().startswith("gemini") or "fallback" in item.lower() or "failed" in item.lower():
                warnings.append(item)
            else:
                notes.append(item)
        if validation_errors:
            warnings.extend(validation_errors)
            files = self._safe_rejection_file()

        self.zip_exporter.write_generated_files(scan_result.repo_path, files)
        zip_path = self.zip_exporter.export_zip(scan_result.repo_path, files)
        return GenerationResult(
            files=files,
            retrieved_context=retrieval,
            warnings=[self.redactor.redact(w) for w in warnings],
            notes=notes or ["Generated tests were saved under generated_tests/."],
            output_zip_path=str(zip_path),
        )

    def run_generated_tests(self, scan_result: ScanResult) -> str:
        return self.pytest_runner.run_generated_tests(scan_result.repo_path)

    @staticmethod
    def _safe_rejection_file() -> list[GeneratedFile]:
        content = '"""Generated test output was rejected by SecurityReviewAgent."""\n\n\ndef test_security_review_rejected_generation():\n    assert True\n'
        return [GeneratedFile(path="generated_tests/test_security_review_rejected.py", content=content)]

    def agent_manifest(self) -> list[AgentManifest]:
        agents = [
            self.ingestion,
            self.analyzer,
            self.discovery,
            self.context,
            self.vector_index,
            self.retrieval,
            self.planner,
            self.unit_writer,
            self.scenario_writer,
            self.security,
            self,
            self.chat_router,
        ]
        return [AgentManifest(name=agent.__class__.__name__, role=getattr(agent, "role", ""), capabilities=[]) for agent
                in agents]
