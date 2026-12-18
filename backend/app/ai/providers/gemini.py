"""Gemini provider placeholder for structured extraction and summarization."""

from app.core.config import get_settings


class GeminiProvider:
    """Adapter for Gemini structured output (configured via GEMINI_API_KEY)."""

    name = "gemini"

    def is_configured(self) -> bool:
        return bool(get_settings().gemini_api_key)
