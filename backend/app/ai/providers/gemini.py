"""Reserved adapter. No client, credentials or network access are used."""

from app.core.config import get_settings


class GeminiProvider:
    name = "gemini"
    external = True

    def is_configured(self) -> bool:
        return bool(get_settings().gemini_api_key)

    def review(self, sentences: list[str]) -> object:
        raise NotImplementedError("External review is not implemented")
