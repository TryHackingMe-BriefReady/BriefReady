"""Factory selecting the configured server-side LLM provider (cached for connection reuse)."""

from __future__ import annotations

from functools import lru_cache

from app.config import Settings, get_settings
from app.providers.base import LLMProvider, LLMProviderError
from app.providers.gemini_provider import GeminiLLMProvider
from app.providers.mock_provider import MockLLMProvider


@lru_cache(maxsize=4)
def _build_cached_provider(
    provider_name: str, api_key: str, model: str
) -> LLMProvider:
    if provider_name == "mock":
        return MockLLMProvider()
    if provider_name == "gemini":
        return GeminiLLMProvider(api_key=api_key, model=model)
    raise LLMProviderError(
        f"Unsupported LLM_PROVIDER '{provider_name}'. Supported: 'gemini', 'mock'."
    )


def get_llm_provider(settings: Settings | None = None) -> LLMProvider:
    cfg = settings or get_settings()
    return _build_cached_provider(cfg.llm_provider, cfg.llm_api_key, cfg.llm_model)
