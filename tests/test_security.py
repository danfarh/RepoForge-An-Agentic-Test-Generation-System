from __future__ import annotations

from src.core.models import GeneratedFile
from src.generation.validators import PytestCodeValidatorTool
from src.security.guards import SafePathTool


def test_generated_path_must_stay_under_generated_tests():
    validator = PytestCodeValidatorTool()
    errors = validator.validate_file(GeneratedFile(path="../test_bad.py", content="def test_x():\n    assert True\n"))
    assert errors


def test_rejects_dangerous_shell_code():
    validator = PytestCodeValidatorTool()
    errors = validator.validate_file(
        GeneratedFile(path="generated_tests/test_bad.py", content="import os\ndef test_x():\n    os.system('echo bad')\n")
    )
    assert errors


def test_https_repo_url_validation():
    safe = SafePathTool()
    assert safe.validate_https_repo_url("https://github.com/example/repo", ("github.com",))
    try:
        safe.validate_https_repo_url("http://github.com/example/repo", ("github.com",))
    except ValueError as exc:
        assert "HTTPS" in str(exc)
    else:
        raise AssertionError("Expected non-HTTPS URL to be rejected")
