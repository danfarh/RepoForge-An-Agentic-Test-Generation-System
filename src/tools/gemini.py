from __future__ import annotations

import json
import random
import time
from typing import Any

from src.config import settings


class GeminiGenerationTool:
    """Strict Gemini JSON generation wrapper with retry/backoff.

    Unit/scenario test generation is LLM-only by default. This tool retries
    transient Gemini 503/429 failures, but it never falls back to deterministic
    test generation when REQUIRE_GEMINI_FOR_GENERATION=true.
    """

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or settings.google_api_key
        self.model = model or settings.gemini_model

    @property
    def available(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    def require_available(self) -> None:
        if not self.available:
            raise RuntimeError(
                "Gemini API key is required for test generation. "
                "Set GEMINI_API_KEY or GOOGLE_API_KEY in your .env file, then restart the app."
            )

    def generate_json(self, prompt: str) -> dict[str, Any]:
        self.require_available()

        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore
        except Exception as exc:  # pragma: no cover
            raise RuntimeError("google-genai is not installed. Run: pip install -e \".[dev]\"") from exc

        client = genai.Client(api_key=self.api_key)
        last_error: Exception | None = None
        retries = max(1, int(settings.gemini_generation_retries))

        for attempt in range(retries):
            try:
                response = client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json"),
                )
                return self._parse_response(response)
            except Exception as exc:
                last_error = exc
                if not self._is_retryable_error(exc) or attempt >= retries - 1:
                    raise
                self._sleep_for_retry(attempt)

        raise RuntimeError(f"Gemini generation failed after retries: {last_error}")

    @staticmethod
    def _parse_response(response: object) -> dict[str, Any]:
        text = getattr(response, "text", "") or ""
        if not text.strip():
            raise RuntimeError("Gemini returned an empty response.")

        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Gemini returned invalid JSON: {exc}") from exc

        if not isinstance(data, dict):
            raise RuntimeError("Gemini JSON response must be an object.")

        return data

    @staticmethod
    def _is_retryable_error(exc: Exception) -> bool:
        text = str(exc).lower()
        return any(
            marker in text
            for marker in [
                "429",
                "503",
                "resource_exhausted",
                "unavailable",
                "overloaded",
                "high demand",
                "rate limit",
                "temporarily",
            ]
        )

    @staticmethod
    def _sleep_for_retry(attempt: int) -> None:
        delay = min(30.0, (2 ** attempt) + random.uniform(0.0, 1.5))
        time.sleep(delay)
