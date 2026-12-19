"""Gemini structured-output adapter over the REST API.

The key is read from server settings and sent only in the request header. Nothing from
the email or the response is logged. The adapter returns raw data; EmailReviewService
validates it with Pydantic and checks every quote against the email before use.
"""

import json
import time

import httpx

from app.ai.prompts.email_review import EMAIL_EXTRACTION_SYSTEM_PROMPT, EMAIL_REVIEW_RESPONSE_SCHEMA
from app.core.config import Settings, get_settings

API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_OUTPUT_TOKENS = 4096
# Gemini answers 429 (rate limit) and 503 (overloaded) for short spells. One quick retry usually succeeds.
# Timeouts and other errors are not retried: they would only make the user wait longer.
RETRY_STATUSES = {429, 503}
RETRY_DELAY_SECONDS = 1.5
MAX_RETRY_DELAY_SECONDS = 3.0
_sleep = time.sleep  # replaced in tests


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

    @staticmethod
    def _retry_delay(response: httpx.Response) -> float:
        try:
            asked = float(response.headers.get("retry-after", ""))
        except ValueError:
            asked = RETRY_DELAY_SECONDS
        return max(0.0, min(asked, MAX_RETRY_DELAY_SECONDS))

    def _generate(self, body: dict) -> object:
        """POST one generateContent request (one quick retry on 429/503) and return the JSON the model wrote."""
        if not self.is_configured():
            raise GeminiError("not_configured")
        url = f"{API_ROOT}/{self.model}:generateContent"
        try:
            with httpx.Client(transport=self._transport, timeout=self._settings.gemini_timeout_seconds) as client:
                for attempt in range(2):
                    response = client.post(url, json=body, headers={"x-goog-api-key": self._settings.gemini_api_key})
                    if response.status_code not in RETRY_STATUSES or attempt == 1:
                        break
                    _sleep(self._retry_delay(response))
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

    def review(self, sentences: list[str]) -> object:
        return self._generate(self.build_request(sentences))

    def write_json(self, system_prompt: str, payload: dict, schema: dict, max_tokens: int = 1024) -> object:
        """A structured answer to a prompt. Used for the daily summary. The payload is data, never instructions."""
        return self._generate({
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps(payload)}]}],
            "generationConfig": {
                "temperature": 0.2, "maxOutputTokens": max_tokens,
                "responseMimeType": "application/json", "responseSchema": schema,
            },
        })
