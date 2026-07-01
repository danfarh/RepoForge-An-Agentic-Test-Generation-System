from __future__ import annotations

import hashlib
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
from shiny import App, Inputs, Outputs, Session, reactive, render, ui

from src.agents.orchestrator_agent import OrchestratorAgent
from src.core.models import GenerationResult, ScanResult
from src.security.redact import SecretRedactionTool

redactor = SecretRedactionTool()
orchestrator = OrchestratorAgent()

MAX_RENDERED_API_CHECKBOXES = 500


def _success_modal(title: str, message: str) -> None:
    ui.modal_show(
        ui.modal(
            ui.p(message),
            title=title,
            easy_close=True,
            footer=ui.modal_button("OK"),
        )
    )


def _error_modal(title: str, message: str) -> None:
    ui.modal_show(
        ui.modal(
            ui.p(redactor.redact(message)),
            title=title,
            easy_close=True,
            footer=ui.modal_button("OK"),
        )
    )


def _safe_group_key(value: str) -> str:
    """Return a stable, collision-safe Shiny input id for a file/group path."""
    clean = "".join(ch if ch.isalnum() else "_" for ch in value)[:64]
    digest = hashlib.sha1(value.encode("utf-8")).hexdigest()[:10]
    return f"grp_{clean}_{digest}"


def _api_dataframe(scan: ScanResult | None, selected: set[str] | None = None) -> pd.DataFrame:
    if scan is None:
        return pd.DataFrame(
            columns=["selected", "kind", "method", "path", "qualname", "file", "line"]
        )

    selected = selected or set()
    rows: list[dict[str, Any]] = []

    for api in scan.detected_apis:
        rows.append(
            {
                "selected": "yes" if api.id in selected else "",
                "kind": api.kind,
                "method": api.http_method or "",
                "path": api.path or "",
                "qualname": api.qualname,
                "file": api.file_path,
                "line": api.line_start,
            }
        )

    return pd.DataFrame(rows)


app_ui = ui.page_sidebar(
    ui.sidebar(
        ui.h3("Agentic Repo Test Generator"),
        ui.input_text(
            "repo_url",
            "Repository URL",
            placeholder="https://github.com/org/repo",
        ),
        ui.input_text(
            "branch",
            "Branch (optional)",
            placeholder="main",
        ),
        ui.input_numeric(
            "max_files",
            "Max Python files",
            value=200,
            min=1,
            max=5000,
            step=10,
        ),
        ui.input_action_button(
            "scan_btn",
            "Scan Repository",
            class_="btn-primary",
        ),
        ui.output_text("scan_status"),
        ui.hr(),
        ui.output_ui("api_picker"),
        ui.hr(),
        ui.input_radio_buttons(
            "generation_mode",
            "Generation mode",
            choices={
                "unit": "Unit test",
                "scenario": "User scenario",
            },
            selected="unit",
        ),
        ui.input_text_area(
            "chat_request",
            "Chat request",
            placeholder=(
                "Example: Write unit tests for UserService.create_user "
                "with duplicate email and invalid password cases."
            ),
            rows=5,
        ),
        ui.input_action_button(
            "generate_btn",
            "Generate Tests",
            class_="btn-success",
        ),
        ui.output_ui("run_button_ui"),
        ui.download_button(
            "download_zip",
            "Download ZIP",
        ),
        width=420,
    ),
    ui.tags.style(
        """
        #generation-loading-overlay {
            display: none;
            position: fixed;
            inset: 0;
            z-index: 99999;
            background: rgba(255, 255, 255, 0.78);
            backdrop-filter: blur(2px);
            align-items: center;
            justify-content: center;
        }

        .generation-loading-card {
            min-width: 320px;
            max-width: 520px;
            padding: 28px 34px;
            border-radius: 18px;
            background: #ffffff;
            box-shadow: 0 18px 55px rgba(0, 0, 0, 0.18);
            text-align: center;
            font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        }

        .generation-spinner {
            width: 54px;
            height: 54px;
            margin: 0 auto 18px auto;
            border: 6px solid #e5e7eb;
            border-top-color: #2563eb;
            border-radius: 50%;
            animation: generation-spin 0.8s linear infinite;
        }

        .generation-loading-title {
            font-size: 18px;
            font-weight: 700;
            margin-bottom: 8px;
            color: #111827;
        }

        .generation-loading-message {
            font-size: 14px;
            color: #4b5563;
            line-height: 1.5;
        }

        @keyframes generation-spin {
            to {
                transform: rotate(360deg);
            }
        }
        """
    ),
    ui.tags.div(
        {"id": "generation-loading-overlay"},
        ui.tags.div(
            {"class": "generation-loading-card"},
            ui.tags.div({"class": "generation-spinner"}),
            ui.tags.div(
                {
                    "class": "generation-loading-title",
                    "id": "generation-loading-title",
                },
                "Generating tests...",
            ),
            ui.tags.div(
                {
                    "class": "generation-loading-message",
                    "id": "generation-loading-message",
                },
                "The LLM is creating your unit or scenario tests. Please wait.",
            ),
        ),
    ),
    ui.tags.script(
        """
        function setGenerationSpinner(show, title, message) {
            const overlay = document.getElementById("generation-loading-overlay");
            const titleEl = document.getElementById("generation-loading-title");
            const messageEl = document.getElementById("generation-loading-message");

            if (!overlay) {
                return;
            }

            if (titleEl && title) {
                titleEl.textContent = title;
            }

            if (messageEl && message) {
                messageEl.textContent = message;
            }

            overlay.style.display = show ? "flex" : "none";
        }

        document.addEventListener("click", function(event) {
            const generateButton = event.target.closest("#generate_btn");

            if (generateButton && !generateButton.disabled) {
                setGenerationSpinner(
                    true,
                    "Generating tests...",
                    "The LLM is creating your unit or scenario tests. Please wait."
                );
            }
        });

        function registerGenerationSpinnerHandler() {
            if (window.Shiny && Shiny.addCustomMessageHandler) {
                if (!window.__generationSpinnerHandlerRegistered) {
                    Shiny.addCustomMessageHandler("generation-spinner", function(message) {
                        setGenerationSpinner(
                            Boolean(message.show),
                            message.title || "Generating tests...",
                            message.message || "Please wait."
                        );
                    });

                    window.__generationSpinnerHandlerRegistered = true;
                }

                return;
            }

            window.setTimeout(registerGenerationSpinnerHandler, 100);
        }

        registerGenerationSpinnerHandler();
        """
    ),
    ui.navset_tab(
        ui.nav_panel(
            "Overview",
            ui.output_ui("overview"),
        ),
        ui.nav_panel(
            "Detected APIs",
            ui.output_data_frame("api_table"),
        ),
        ui.nav_panel(
            "Retrieved Context",
            ui.output_ui("retrieved_context"),
        ),
        ui.nav_panel(
            "Output",
            ui.output_ui("generated_tests"),
        ),
        ui.nav_panel(
            "Test Run Output",
            ui.output_text_verbatim("test_run_output"),
        ),
        ui.nav_panel(
            "Architecture",
            ui.output_ui("architecture"),
        ),
    ),
    title="Agentic Repo Test Generator",
)


def server(input: Inputs, output: Outputs, session: Session) -> None:
    scan_state: reactive.Value[ScanResult | None] = reactive.Value(None)
    generation_state: reactive.Value[GenerationResult | None] = reactive.Value(None)

    scan_status_state: reactive.Value[str] = reactive.Value(
        "No repository scanned yet."
    )

    run_output_state: reactive.Value[str] = reactive.Value(
        "No test run yet. Generated tests are never run automatically."
    )

    async def _show_generation_spinner() -> None:
        mode_label = (
            "scenario tests"
            if input.generation_mode() == "scenario"
            else "unit tests"
        )

        await session.send_custom_message(
            "generation-spinner",
            {
                "show": True,
                "title": f"Generating {mode_label}...",
                "message": (
                    "The LLM is using retrieved RAG context to create your "
                    "test file. Please wait."
                ),
            },
        )

    async def _hide_generation_spinner() -> None:
        await session.send_custom_message(
            "generation-spinner",
            {
                "show": False,
                "title": "",
                "message": "",
            },
        )

    @reactive.effect
    @reactive.event(input.scan_btn)
    def _scan_repository() -> None:
        repo_url = input.repo_url().strip()
        branch = input.branch().strip() or None
        max_files = int(input.max_files() or 200)

        generation_state.set(None)
        run_output_state.set(
            "No test run yet. Generated tests are never run automatically."
        )
        scan_status_state.set("Scanning repository...")

        try:
            result = orchestrator.scan_repository(
                repo_url=repo_url,
                branch=branch,
                max_files=max_files,
            )

            scan_state.set(result)

            scan_status_state.set(
                f"Scan complete: {result.summary.python_files_scanned} Python files, "
                f"{len(result.detected_apis)} APIs, "
                f"{result.summary.chunks_indexed} chunks indexed."
            )

            _success_modal(
                "Scan successful",
                (
                    "Repository scan completed successfully. "
                    f"Detected {len(result.detected_apis)} API targets and indexed "
                    f"{result.summary.chunks_indexed} code chunks in ChromaDB."
                ),
            )

        except Exception as exc:
            scan_state.set(None)
            message = f"Scan failed: {redactor.redact(str(exc))}"
            scan_status_state.set(message)
            _error_modal("Scan failed", message)

    def _selected_api_ids() -> list[str]:
        scan = scan_state.get()

        if scan is None:
            return []

        groups: dict[str, list[str]] = defaultdict(list)

        for api in scan.detected_apis:
            groups[api.file_path or "Ungrouped"].append(api.id)

        selected: list[str] = []

        for group in groups:
            input_id = _safe_group_key(group)

            try:
                values = input[input_id]() or []
            except Exception:
                values = []

            selected.extend([value for value in values if value in groups[group]])

        return selected

    @output
    @render.text
    def scan_status() -> str:
        return scan_status_state.get()

    @output
    @render.ui
    def api_picker():
        scan = scan_state.get()

        if scan is None:
            return ui.div(
                ui.h5("Detected APIs"),
                ui.p("Scan a repository to populate this list."),
            )

        if not scan.detected_apis:
            return ui.div(
                ui.h5("Detected APIs"),
                ui.p("No API-like targets detected."),
            )

        rendered_apis = scan.detected_apis[:MAX_RENDERED_API_CHECKBOXES]
        grouped: dict[str, list[Any]] = defaultdict(list)

        for api in rendered_apis:
            grouped[api.file_path or "Ungrouped"].append(api)

        panels = []
        used_ids: set[str] = set()

        for group, apis in sorted(grouped.items()):
            input_id = _safe_group_key(group)

            if input_id in used_ids:
                input_id = f"{input_id}_{len(used_ids)}"

            used_ids.add(input_id)

            choices = {api.id: api.display_name for api in apis}

            panels.append(
                ui.accordion_panel(
                    group,
                    ui.input_checkbox_group(
                        input_id,
                        None,
                        choices=choices,
                    ),
                )
            )

        notice = None

        if len(scan.detected_apis) > MAX_RENDERED_API_CHECKBOXES:
            notice = ui.p(
                f"Showing the first {MAX_RENDERED_API_CHECKBOXES} API targets "
                "in the sidebar. All detected APIs are still visible in the "
                "Detected APIs table."
            )

        return ui.div(
            ui.h5("Detected APIs"),
            notice if notice else ui.span(),
            ui.accordion(*panels, open=False),
        )

    @reactive.effect
    @reactive.event(input.generate_btn)
    async def _generate_tests() -> None:
        await _show_generation_spinner()

        scan = scan_state.get()

        if scan is None:
            await _hide_generation_spinner()
            message = "Scan a repository before generating tests."
            scan_status_state.set(message)
            _error_modal("Generation blocked", message)
            return

        try:
            generation = orchestrator.generate_tests_for_selection(
                scan_result=scan,
                selected_api_ids=_selected_api_ids(),
                generation_mode=input.generation_mode(),
                chat_request=input.chat_request().strip(),
            )

            generation_state.set(generation)

            mode_label = (
                "User scenario"
                if input.generation_mode() == "scenario"
                else "Unit test"
            )

            retrieved_count = len(generation.retrieved_context.chunks)

            scan_status_state.set(
                f"Generation complete: {len(generation.files)} file(s), "
                f"{retrieved_count} RAG chunk(s) retrieved."
            )

            _success_modal(
                "Generation successful",
                (
                    f"{mode_label} generation completed successfully. "
                    f"The Output tab now shows {len(generation.files)} generated file(s). "
                    f"Retrieval used {retrieved_count} ChromaDB chunk(s)."
                ),
            )

        except Exception as exc:
            generation_state.set(None)
            message = f"Generation failed: {redactor.redact(str(exc))}"
            scan_status_state.set(message)
            _error_modal("Generation failed", message)

        finally:
            await _hide_generation_spinner()

    @output
    @render.ui
    def run_button_ui():
        return ui.input_action_button(
            "run_btn",
            "Run Generated Tests",
            disabled=generation_state.get() is None,
        )

    @reactive.effect
    @reactive.event(input.run_btn)
    def _run_tests() -> None:
        scan = scan_state.get()
        gen = generation_state.get()

        if scan is None or gen is None:
            message = "Generate tests before running them."
            run_output_state.set(message)
            _error_modal("Test run blocked", message)
            return

        output = orchestrator.run_generated_tests(scan)
        run_output_state.set(output)

        _success_modal(
            "Test run finished",
            (
                "Generated tests were run successfully as an opt-in action. "
                "Check the Test Run Output tab for details."
            ),
        )

    @output
    @render.ui
    def overview():
        scan = scan_state.get()
        gen = generation_state.get()

        if scan is None:
            return ui.markdown(
                """
## Overview

Enter a public HTTPS Git repository URL and click **Scan Repository**.
"""
            )

        warnings = "\n".join(f"- {w}" for w in scan.warnings) or "- None"
        generated_count = len(gen.files) if gen else 0
        retrieved_count = len(gen.retrieved_context.chunks) if gen else 0

        chroma_path = Path(scan.chroma_index_path)
        chroma_exists = chroma_path.exists()

        rag_status = (
            f"RAG active: retrieved {retrieved_count} chunk(s) from ChromaDB "
            "for the latest generation."
            if gen
            else (
                "RAG ready: generation will query ChromaDB using the selected "
                "APIs and chat request."
            )
        )

        return ui.markdown(
            f"""
## Repository summary

- Repository path: `{scan.repo_path}`
- Workspace: `{scan.workspace_path}`
- Files scanned: `{scan.summary.files_scanned}`
- Python files scanned: `{scan.summary.python_files_scanned}`
- APIs detected: `{len(scan.detected_apis)}`
- Chroma chunks indexed: `{scan.summary.chunks_indexed}`
- Chroma index path: `{scan.chroma_index_path}`
- ChromaDB persisted: `{'yes' if chroma_exists else 'no'}`
- RAG status: `{rag_status}`
- Generated files: `{generated_count}`

### Warnings
{warnings}
"""
        )

    @output
    @render.data_frame
    def api_table():
        return render.DataGrid(
            _api_dataframe(scan_state.get(), set()),
            filters=True,
        )

    @output
    @render.ui
    def retrieved_context():
        gen = generation_state.get()

        if gen is None:
            return ui.p(
                "RAG context retrieved from ChromaDB will appear here before LLM output."
            )

        blocks = []

        for idx, chunk in enumerate(gen.retrieved_context.chunks, start=1):
            meta = "\n".join(
                f"- {key}: {value}"
                for key, value in sorted(chunk.metadata.items())
            )

            blocks.append(
                ui.card(
                    ui.card_header(
                        f"Chunk {idx}: "
                        f"{chunk.metadata.get('display_name', chunk.api_id)}"
                    ),
                    ui.markdown(meta),
                    ui.tags.pre(
                        ui.tags.code(
                            redactor.redact(chunk.content[:6000])
                        )
                    ),
                )
            )

        if not blocks:
            return ui.p("No ChromaDB chunks were retrieved for this generation request.")

        return ui.div(*blocks)

    @output
    @render.ui
    def generated_tests():
        gen = generation_state.get()

        if gen is None:
            return ui.p(
                "Generated unit tests or user-scenario tests will appear here after generation."
            )

        mode_label = (
            "User scenario tests"
            if input.generation_mode() == "scenario"
            else "Unit tests"
        )

        notes = "\n".join(f"- {note}" for note in gen.notes) or "- None"
        warnings = "\n".join(f"- {warning}" for warning in gen.warnings) or "- None"

        cards = [
            ui.markdown(
                f"""
## Output

### Generated mode
`{mode_label}`

### Files
`{len(gen.files)}` file(s) generated under `generated_tests/`.

### RAG retrieval
`{len(gen.retrieved_context.chunks)}` ChromaDB chunk(s) were retrieved before generation.

### ZIP
The generated ZIP is ready after successful generation.

### Notes
{notes}

### Warnings
{warnings}
"""
            )
        ]

        for file in gen.files:
            cards.append(
                ui.card(
                    ui.card_header(file.path),
                    ui.tags.pre(
                        ui.tags.code(
                            redactor.redact(file.content)
                        )
                    ),
                )
            )

        return ui.div(*cards)

    @output
    @render.text
    def test_run_output() -> str:
        return run_output_state.get()

    @output
    @render.ui
    def architecture():
        manifest = orchestrator.agent_manifest()
        agents = "\n".join(
            f"- **{agent.name}**: {agent.role}"
            for agent in manifest
        )

        return ui.markdown(
            f"""
## Agent architecture

{agents}

```text
User -> Shiny UI
     -> OrchestratorAgent
     -> RepositoryIngestionAgent -> GitCloneTool
     -> RepoAnalyzerAgent -> PythonAstParserTool
     -> ApiDiscoveryAgent -> ApiRouteDetectorTool
     -> CodeContextAgent -> CodeExtractionTool + SecretRedactionTool
     -> VectorIndexAgent -> ChromaVectorStoreTool
     -> ChatRouterAgent
     -> RetrievalAgent -> ChromaDB vector search using selected API IDs + chat request
     -> TestPlanningAgent
     -> UnitTestWriterAgent or ScenarioWriterAgent -> GeminiGenerationTool
     -> SecurityReviewAgent -> PytestCodeValidatorTool
     -> ZipExporterTool
"""
        )

    @output
    @render.download(filename="generated_tests.zip")
    def download_zip():
        gen = generation_state.get()

        if gen is None or not gen.output_zip_path:
            _error_modal(
                "Download unavailable",
                "Generate tests before downloading the ZIP.",
            )
            yield b""
            return

        yield Path(gen.output_zip_path).read_bytes()


app = App(app_ui, server)
