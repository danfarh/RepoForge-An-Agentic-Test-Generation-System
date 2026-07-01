from __future__ import annotations

import re

from src.core.models import ApiTarget, CodeChunk, GeneratedFile


def _safe_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", value).strip("_").lower()
    return cleaned or "target"


def generate_fallback_unit_tests(targets: list[ApiTarget], chunks: list[CodeChunk], chat_request: str = "") -> list[
    GeneratedFile]:
    if not targets:
        content = (
            '"""Fallback unit tests.\n\n'
            'No API target was selected or retrieved. Add a specific endpoint/function/class selection in the UI.\n'
            '"""\n\n\n'
            'def test_generation_placeholder():\n'
            '    assert True\n'
        )
        return [GeneratedFile(path="generated_tests/test_placeholder.py", content=content)]

    files: list[GeneratedFile] = []
    for target in targets:
        module = target.module
        qualname = target.qualname
        test_name = _safe_name(qualname.replace(".", "_"))
        content = f'''"""Generated fallback unit tests for {target.display_name}.

These tests are structural because no Gemini API key was available or behavior could not be inferred safely.
User request: {chat_request or "N/A"}
"""

import importlib
import inspect

import pytest


MODULE_NAME = {module!r}
QUALNAME = {qualname!r}


def resolve_target():
    module = importlib.import_module(MODULE_NAME)
    current = module
    for part in QUALNAME.split("."):
        current = getattr(current, part)
    return current


def test_{test_name}_symbol_exists():
    target = resolve_target()
    assert target is not None


def test_{test_name}_signature_is_inspectable():
    target = resolve_target()
    if inspect.isclass(target):
        assert inspect.isclass(target)
    else:
        signature = inspect.signature(target)
        assert signature is not None


def test_{test_name}_behavior_todo():
    pytest.skip("TODO: Add behavior-specific assertions for valid input, invalid input, missing input, and boundary cases.")
'''
        files.append(GeneratedFile(path=f"generated_tests/test_{test_name}.py", content=content))
    return files
