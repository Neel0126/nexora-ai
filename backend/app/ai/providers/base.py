"""Base protocol for AI providers."""

from typing import Protocol


class AIProvider(Protocol):
    """Interface implemented by structured LLM provider adapters."""

    name: str

    def is_configured(self) -> bool:
        """Return True when credentials/configuration are available."""
        ...
