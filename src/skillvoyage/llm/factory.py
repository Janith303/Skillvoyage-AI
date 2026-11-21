"""Build the configured LLM client from settings."""

from skillvoyage.config import Settings
from skillvoyage.errors import ConfigurationError
from skillvoyage.llm.base import LLMClient
from skillvoyage.llm.openai_compat import OpenAICompatClient
from skillvoyage.llm.router import FallbackLLM


def build_llm(settings: Settings) -> LLMClient:
    """Create a fallback chain of every provider that has an API key.

    Raises:
        ConfigurationError: If no provider is configured.
    """
    if not settings.providers:
        msg = (
            "No LLM provider configured. Set GEMINI_API_KEY (or GROQ_API_KEY / "
            "DASHSCOPE_API_KEY) in .env, or run the demo without --live."
        )
        raise ConfigurationError(msg)
    return FallbackLLM(
        [OpenAICompatClient(p, min_interval=settings.llm_min_interval) for p in settings.providers]
    )
