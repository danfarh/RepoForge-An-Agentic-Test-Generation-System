from __future__ import annotations

import ast

from src.core.models import ApiTarget, CodeChunk
from src.security.redact import SecretRedactionTool
from src.tools.ast_parser import ParsedPythonFile


class CodeExtractionTool:
    def __init__(self, redactor: SecretRedactionTool | None = None) -> None:
        self.redactor = redactor or SecretRedactionTool()

    def extract_chunk(self, target: ApiTarget, parsed: ParsedPythonFile) -> CodeChunk:
        lines = parsed.source.splitlines()
        import_block = self._extract_import_block(parsed)
        global_context = self._top_level_assignments(parsed, lines)
        target_source = self._target_source(target, parsed, lines)
        model_context = self._pydantic_models(parsed, lines)
        helper_context = self._nearby_helpers(target, parsed, lines)
        parts = [
            f"# API target: {target.display_name}",
            f"# Kind: {target.kind}",
            f"# Framework: {target.framework or 'unknown'}",
            f"# Module: {target.module}",
            f"# File: {target.file_path}:{target.line_start}-{target.line_end}",
            f"# Signature: {target.signature}",
            f"# Docstring: {target.docstring or ''}",
        ]
        if import_block:
            parts.append("\n# Imports\n" + import_block)
        if global_context:
            parts.append("\n# Top-level constants and simple assignments\n" + global_context)
        parts.append("\n# Target source\n" + target_source)
        if model_context:
            parts.append("\n# Related Pydantic models\n" + model_context)
        if helper_context:
            parts.append("\n# Nearby helper functions\n" + helper_context)
        content = self.redactor.redact("\n".join(parts))
        metadata = {
            "api_id": target.id,
            "display_name": target.display_name,
            "kind": target.kind,
            "framework": target.framework or "",
            "file_path": target.file_path,
            "module": target.module,
            "qualname": target.qualname,
            "http_method": target.http_method or "",
            "path": target.path or "",
        }
        return CodeChunk(id=f"chunk-{target.id}", api_id=target.id, content=content, metadata=metadata)

    def _extract_import_block(self, parsed: ParsedPythonFile) -> str:
        snippets: list[str] = []
        lines = parsed.source.splitlines()
        for node in parsed.imports:
            start = getattr(node, "lineno", 1)
            end = getattr(node, "end_lineno", start)
            snippets.append("\n".join(lines[start - 1: end]))
        return "\n".join(snippets)

    def _top_level_assignments(self, parsed: ParsedPythonFile, lines: list[str]) -> str:
        snippets: list[str] = []
        for node in parsed.tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                start = getattr(node, "lineno", 1)
                end = getattr(node, "end_lineno", start)
                if end - start <= 3:
                    snippets.append("\n".join(lines[start - 1: end]))
        return "\n".join(snippets[:20])

    def _target_source(self, target: ApiTarget, parsed: ParsedPythonFile, lines: list[str]) -> str:
        start, end = target.line_start, target.line_end
        if target.kind == "method" and "." in target.qualname:
            class_name = target.qualname.split(".", 1)[0]
            for node in parsed.tree.body:
                if isinstance(node, ast.ClassDef) and node.name == class_name:
                    start = getattr(node, "lineno", start)
                    end = getattr(node, "end_lineno", end)
                    break
        return "\n".join(lines[start - 1: end])

    def _pydantic_models(self, parsed: ParsedPythonFile, lines: list[str]) -> str:
        snippets: list[str] = []
        for node in parsed.tree.body:
            if isinstance(node, ast.ClassDef) and any(self._base_name(base) == "BaseModel" for base in node.bases):
                start = getattr(node, "lineno", 1)
                end = getattr(node, "end_lineno", start)
                snippets.append("\n".join(lines[start - 1: end]))
        return "\n\n".join(snippets)

    def _nearby_helpers(self, target: ApiTarget, parsed: ParsedPythonFile, lines: list[str]) -> str:
        snippets: list[str] = []
        for node in parsed.tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.name.startswith("_"):
                continue
            start = getattr(node, "lineno", 1)
            end = getattr(node, "end_lineno", start)
            if target.qualname == node.name or target.qualname.endswith("." + node.name):
                continue
            if abs(start - target.line_start) <= 40 and (end - start) <= 40:
                snippets.append("\n".join(lines[start - 1: end]))
        return "\n\n".join(snippets[:3])

    def _base_name(self, node: ast.AST) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            return node.attr
        return ""

    def extract_for_targets(self, targets: list[ApiTarget], parsed_files: list[ParsedPythonFile]) -> list[CodeChunk]:
        by_path = {parsed.relative_path: parsed for parsed in parsed_files}
        return [self.extract_chunk(target, by_path[target.file_path]) for target in targets if
                target.file_path in by_path]
