# RepoForge AI

## An Agentic Test Generation System for Public Code Repositories

RepoForge AI is an AI-powered software engineering tool that scans a public Git repository, discovers API targets and code structures, retrieves relevant source-code context with RAG, and generates pytest unit tests or user scenario tests using an LLM.

The system is designed for Python repositories and currently focuses on frameworks such as FastAPI, Django, Django REST Framework, Flask, and normal Python functions/classes.

---

## Features

- Scan public HTTPS Git repositories
- Detect API targets, routes, functions, classes, serializers, and framework patterns
- Build code chunks from repository files
- Store and retrieve context with ChromaDB
- Use Retrieval-Augmented Generation for better test generation
- Generate pytest unit tests
- Generate user scenario tests
- Support FastAPI and Django/DRF-style test generation
- Validate generated tests for safer output
- Export generated tests as a ZIP file
- Optionally run generated tests from the UI
- Web interface built with FastAPI and Shiny for Python

---

## Project Name

**RepoForge AI** means the system takes a raw code repository and forges it into useful software testing artifacts.

---

## System Workflow

1. User enters a public repository URL.
2. RepoForge AI clones the repository into a local workspace.
3. The system scans Python source files.
4. API targets and testable code units are detected.
5. Code context is extracted, cleaned, and indexed.
6. ChromaDB stores retrieved code chunks for RAG.
7. The user selects Unit Test or User Scenario mode.
8. Gemini LLM generates final pytest test files.
9. Security and syntax validators check the generated files.
10. The output is shown in the UI and can be downloaded as a ZIP.

---

## Architecture

RepoForge AI uses an agent-based architecture.

Main agents:

- `RepositoryIngestionAgent`
- `RepoAnalyzerAgent`
- `ApiDiscoveryAgent`
- `CodeContextAgent`
- `VectorIndexAgent`
- `RetrievalAgent`
- `ChatRouterAgent`
- `TestPlanningAgent`
- `UnitTestWriterAgent`
- `ScenarioWriterAgent`
- `SecurityReviewAgent`
- `OrchestratorAgent`

The `OrchestratorAgent` controls the full workflow and connects the scan pipeline, retrieval pipeline, generation pipeline, and export pipeline.

---

## Technology Stack

- Python 3.11+
- FastAPI
- Shiny for Python
- ChromaDB
- Gemini API
- Pytest
- Pytest-Django
- Django REST Framework
- HTTPX
- Pydantic
- GitPython / Git CLI

---

## Installation

Clone this repository:

```bash
git clone <your-repository-url>
cd <your-project-folder>
```

Create and activate a virtual environment:

```bash
python -m venv .venv
```

On Windows:

```bash
.venv\Scripts\activate
```

On macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -e ".[dev]"
```

Or, if you use `requirements.txt`:

```bash
pip install -r requirements.txt
```

---

## Environment Variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash

EMBEDDING_PROVIDER=local
REQUIRE_GEMINI_FOR_GENERATION=true

MAX_CONTEXT_CHARS=8000
CHROMA_ADD_BATCH_SIZE=32
REPO_TEST_AGENT_WORKSPACE_ROOT=workspace
```

### Notes

- `GEMINI_API_KEY` is required for final unit/scenario test generation.
- Local embeddings are used by default to reduce API quota usage during scanning.
- Gemini is still required for final test generation.
- If you want Google embeddings instead of local embeddings, set:

```env
EMBEDDING_PROVIDER=google
GOOGLE_EMBEDDING_MODEL=gemini-embedding-001
```

---

## Running the Application

Start the app:

```bash
python main.py
```

Then open:

```text
http://localhost:8000
```

The app runs with FastAPI and mounts the Shiny UI.

---

## User Interface

The UI includes:

- Repository URL input
- Optional branch input
- Max Python files limit
- Scan Repository button
- Detected API picker
- Generation mode selector
- Chat request box
- Generate Tests button
- Run Generated Tests button
- Download ZIP button

Main tabs:

- Overview
- Detected APIs
- Retrieved Context
- Output
- Test Run Output
- Architecture

---

## Generating Tests

After scanning a repository:

1. Select one or more detected API targets.
2. Choose generation mode:
   - Unit Test
   - User Scenario
3. Write an optional natural-language request.
4. Click **Generate Tests**.
5. Review the generated files in the Output tab.
6. Download the ZIP file if needed.

Example request:

```text
Generate user scenario tests for login, including success, missing password, invalid username, and incorrect password cases.
```

---

## Running Generated Tests

Generated tests are not executed automatically.

To run them from the UI:

1. Generate tests first.
2. Click **Run Generated Tests**.
3. Check the **Test Run Output** tab.

This is done intentionally for safety and user control.

---

## Output Structure

Generated files are stored under:

```text
generated_tests/
```

Example output:

```text
generated_tests/
├── __init__.py
├── conftest.py
└── test_user_login_scenario.py
```

The system also creates a downloadable ZIP package containing the generated tests.

---

## Safety Rules

RepoForge AI validates generated files before saving or exporting them.

The system rejects or blocks unsafe patterns such as:

- `os.system`
- `subprocess` with unsafe shell usage
- `shell=True`
- `rm -rf`
- path traversal
- writes outside `generated_tests/`
- unsafe imports
- dangerous file operations

For Django/DRF scenario tests, the validator also checks that project modules are not imported at the wrong time before Django settings are configured.

---

## Supported Frameworks

Current focus:

- FastAPI
- Django
- Django REST Framework
- Flask
- General Python functions and classes

FastAPI tests usually use:

```python
from fastapi.testclient import TestClient
```

Django/DRF tests usually use:

```python
from rest_framework.test import APIClient
```

---

## Limitations

RepoForge AI is currently focused on Python repositories.

It may not fully support:

- JavaScript/TypeScript projects
- Java projects
- C# projects
- Go projects
- very large monorepos
- projects with complex runtime configuration
- private repositories
- repositories that require secrets or external services

Some generated scenario tests may use mock views if the real route or application entry point cannot be discovered.

---

## Evaluation

The project can be evaluated using:

- test generation success rate
- validation pass rate
- pytest execution result
- relevance of retrieved RAG chunks
- quality of generated scenarios
- developer review
- correctness of imports and framework setup
- usefulness of downloaded test artifacts

---

## Common Errors

### Gemini quota or 503 error

If Gemini returns quota or high-demand errors, retry later or reduce context size:

```env
MAX_CONTEXT_CHARS=8000
```

The system uses retry/backoff for temporary generation errors.

### Missing Django REST Framework

If generated DRF tests fail with:

```text
ModuleNotFoundError: No module named 'rest_framework'
```

Install:

```bash
pip install django djangorestframework pytest-django
```

### Django settings are not configured

If a generated test imports Django project modules too early, regenerate tests using the latest version of the app. The current validator is designed to reject bad top-level Django imports.

---

## Development

Run project tests:

```bash
pytest -q
```

Recommended:

```bash
PYTHONPATH=. pytest -q
```

Clean generated runtime files:

```bash
rm -rf workspace
```

On Windows PowerShell:

```powershell
Remove-Item -Recurse -Force workspace
```

---

## Suggested Project Structure

```text
.
├── app.py
├── main.py
├── pyproject.toml
├── requirements.txt
├── README.md
├── src/
│   ├── agents/
│   ├── core/
│   ├── generation/
│   ├── security/
│   └── tools/
├── tests/
└── workspace/
```

---

## Future Work

Planned improvements:

- stronger Django/DRF URL discovery
- better FastAPI app import detection
- support for JavaScript/TypeScript repositories
- support for Java and Go repositories
- improved test repair loop
- generated coverage reports
- CI/CD integration
- GitHub Actions export
- automatic pull request creation

---
