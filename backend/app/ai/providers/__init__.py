"""LLM provider adapters (e.g., Gemini, local rule fallback)."""

from app.ai.providers.base import AIProvider
from app.ai.providers.gemini import GeminiProvider

__all__ = ["AIProvider", "GeminiProvider"]
