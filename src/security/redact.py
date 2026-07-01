from __future__ import annotations

import re


class SecretRedactionTool:
    """Redacts common secrets before code is embedded, shown, or sent to an LLM."""

    _assignment_patterns = [
        re.compile(r"(?i)(api[_-]?key|secret|token|password|passwd|private[_-]?key)(\s*[:=]\s*)(['\"])[^'\"]{4,}\3"),
        re.compile(r"(?i)(authorization\s*[:=]\s*)(['\"])(bearer\s+)?[^'\"]{8,}\2"),
    ]
    _generic_patterns = [
        re.compile(r"AKIA[0-9A-Z]{16}"),
        re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),
        re.compile(r"ghp_[0-9A-Za-z]{20,}"),
        re.compile(r"xox[baprs]-[0-9A-Za-z-]{10,}"),
    ]

    def redact(self, text: str | None) -> str:
        if not text:
            return ""
        redacted = text
        for pattern in self._assignment_patterns:
            redacted = pattern.sub(lambda m: f"{m.group(1)}{m.group(2)}{m.group(3)}[REDACTED]{m.group(3)}", redacted)
        for pattern in self._generic_patterns:
            redacted = pattern.sub("[REDACTED_SECRET]", redacted)
        return redacted
