"""Gemini structured-output adapter over the REST API.

The key is read from server settings and sent only in the request header. Nothing from
the email or the response is logged. The adapter returns raw data; EmailReviewService
validates it with Pydantic and checks every quote against the email before use.
"""

import json

import httpx

from app.ai.prompts.email_review import EMAIL_EXTRACTION_SYSTEM_PROMPT, EMAIL_REVIEW_RESPONSE_SCHEMA
from app.core.config import Settings, get_settings

API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_OUTPUT_TOKENS = 4096


class GeminiError(Exception):
    """Network failure, timeout, HTTP error or unreadable response. Holds no content."""


class GeminiProvider:
    name = "gemini"
    external = True

    def __init__(self, settings: Settings | None = None, transport: httpx.BaseTransport | None = None) -> None:
        self._settings = settings or get_settings()
        self._transport = transport

    @property
    def model(self) -> str:
        return self._settings.gemini_model

    def is_configured(self) -> bool:
        return bool(self._settings.gemini_api_key)

    def build_request(self, sentences: list[str]) -> dict:
        return {
            "systemInstruction": {"parts": [{"text": EMAIL_EXTRACTION_SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps({"sentences": sentences})}]}],
            "generationConfig": {
                "temperature": 0,
                "maxOutputTokens": MAX_OUTPUT_TOKENS,
                "responseMimeType": "application/json",
                "responseSchema": EMAIL_REVIEW_RESPONSE_SCHEMA,
            },
        }

    def review(self, sentences: list[str]) -> object:
        if not self.is_configured():
            raise GeminiError("not_configured")
        url = f"{API_ROOT}/{self.model}:generateContent"
        try:
            with httpx.Client(transport=self._transport, timeout=self._settings.gemini_timeout_seconds) as client:
                response = client.post(
                    url, json=self.build_request(sentences),
                    headers={"x-goog-api-key": self._settings.gemini_api_key},
                )
        except httpx.TimeoutException:
            raise GeminiError("timeout") from None
        except httpx.HTTPError:
            raise GeminiError("network") from None
        if response.status_code != 200:
            raise GeminiError(f"http_{response.status_code}")
        try:
            data = response.json()
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
            return json.loads(text)
        except Exception:
            raise GeminiError("unreadable_response") from None
