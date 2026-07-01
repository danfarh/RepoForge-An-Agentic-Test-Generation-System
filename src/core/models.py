from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

GenerationMode = Literal["unit", "scenario"]
TargetKind = Literal["endpoint", "function", "class", "method"]


class ApiTarget(BaseModel):
    id: str
    kind: TargetKind
    framework: str | None = None
    http_method: str | None = None
    path: str | None = None
    module: str
    qualname: str
    file_path: str
    line_start: int
    line_end: int
    signature: str
    docstring: str | None = None
    display_name: str
    decorators: list[str] = Field(default_factory=list)


class CodeChunk(BaseModel):
    id: str
    api_id: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class RepoSummary(BaseModel):
    repo_url: str
    branch: str | None = None
    repo_path: str
    files_scanned: int = 0
    python_files_scanned: int = 0
    api_count: int = 0
    chunks_indexed: int = 0
    warnings: list[str] = Field(default_factory=list)


class ScanResult(BaseModel):
    workspace_path: str
    repo_path: str
    repo_summary: dict[str, Any] = Field(default_factory=dict)
    summary: RepoSummary
    detected_apis: list[ApiTarget] = Field(default_factory=list)
    chroma_index_path: str
    warnings: list[str] = Field(default_factory=list)


class RetrievalResult(BaseModel):
    query: str
    chunks: list[CodeChunk] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class GeneratedFile(BaseModel):
    path: str
    content: str


class GenerationRequest(BaseModel):
    selected_api_ids: list[str] = Field(default_factory=list)
    generation_mode: GenerationMode
    chat_request: str = ""


class GenerationResult(BaseModel):
    files: list[GeneratedFile] = Field(default_factory=list)
    retrieved_context: RetrievalResult
    warnings: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    output_zip_path: str | None = None


class AgentManifest(BaseModel):
    name: str
    role: str
    capabilities: list[str] = Field(default_factory=list)
