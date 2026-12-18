"""Preview providers have no task store, tool execution or authorization capability."""

from typing import Protocol


class AIProvider(Protocol):
    name: str
    external: bool

    def review(self, sentences: list[str]) -> object:
        """Return a ProviderReview or equivalent structured data for validation."""
        ...
