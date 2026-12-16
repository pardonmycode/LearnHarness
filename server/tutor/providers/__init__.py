"""AI providers behind one small interface: local vLLM, ChatGPT (OpenAI) and Claude (Anthropic
API or the Claude Code CLI with the computer's login).

vLLM serves the OpenAI-compatible API, so vLLM and ChatGPT share the ``openai`` SDK with
different base URLs. Claude uses the official ``anthropic`` SDK, or ``claude -p`` without a
key. Which one answers is chosen in the admin (``AiSettings``); keys come from the environment only.
"""

from __future__ import annotations

import time

from django.core.cache import cache

from ..models import AiSettings
from .anthropic_provider import FALLBACK_BETA, FALLBACK_MODELS, AnthropicProvider
from .base import Message, Provider, ProviderError, Usage, parse_json
from .claude_cli_provider import ClaudeCliProvider
from .openai_provider import OpenAICompatibleProvider

__all__ = [
    "AnthropicProvider",
    "ClaudeCliProvider",
    "FALLBACK_BETA",
    "FALLBACK_MODELS",
    "Message",
    "OpenAICompatibleProvider",
    "PING_CACHE_SECONDS",
    "Provider",
    "ProviderError",
    "Usage",
    "adopt_first_model",
    "connection_problem",
    "get_provider",
    "model_available",
    "parse_json",
]


def get_provider(settings: AiSettings | None = None) -> Provider:
    settings = settings or AiSettings.load()
    model = settings.active_model
    if not model:
        raise ProviderError("Für den aktiven Anbieter ist kein Modell eingetragen.")
    if settings.provider == AiSettings.Provider.CLAUDE_CLI:
        return ClaudeCliProvider(model, settings.max_output_tokens, settings.anthropic_effort)
    key = AiSettings.api_key(settings.provider)
    if settings.provider == AiSettings.Provider.ANTHROPIC:
        if not key:
            raise ProviderError("ANTHROPIC_API_KEY fehlt in server/.env.")
        return AnthropicProvider(model, settings.max_output_tokens, key, settings.anthropic_effort)
    if settings.provider == AiSettings.Provider.OPENAI:
        if not key:
            raise ProviderError("OPENAI_API_KEY fehlt in server/.env.")
        return OpenAICompatibleProvider(
            settings.provider, model, settings.max_output_tokens, None, key
        )
    return OpenAICompatibleProvider(
        settings.provider, model, settings.max_output_tokens, settings.vllm_base_url, key
    )


def adopt_first_model(settings: AiSettings) -> str | None:
    """Connection test of a local vLLM: the first model the server names becomes the model.

    None when the server cannot be reached or offers no model; then nothing changes."""
    if settings.provider != AiSettings.Provider.VLLM:
        return None
    provider = OpenAICompatibleProvider(
        settings.provider,
        settings.vllm_model,
        settings.max_output_tokens,
        settings.vllm_base_url,
        AiSettings.api_key(settings.provider),
        timeout=MODEL_LIST_TIMEOUT,
    )
    first = provider.first_model()
    if first and first != settings.vllm_model:
        settings.vllm_model = first
        settings.save()
    return first


def connection_problem(settings: AiSettings) -> str | None:
    """For the admin's connection test: why Claude cannot answer, in plain words."""
    if settings.provider not in (AiSettings.Provider.ANTHROPIC, AiSettings.Provider.CLAUDE_CLI):
        return None
    try:
        provider = get_provider(settings)
    except ProviderError as exc:
        return str(exc)
    if isinstance(provider, AnthropicProvider | ClaudeCliProvider):
        return provider.diagnose()
    return None


PING_CACHE_SECONDS = 60
MODEL_LIST_TIMEOUT = 5  # a vLLM that is down must not block the test stand for minutes


def model_available(force: bool = False) -> tuple[bool, int | None]:
    """Is the active model reachable? Cached, because the app asks every few seconds."""
    settings = AiSettings.load()
    key = f"tutor:ping:{settings.provider}:{settings.active_model}:{settings.updated_at}"
    cached = None if force else cache.get(key)
    if cached is not None:
        return tuple(cached)  # type: ignore[return-value]
    started = time.monotonic()
    try:
        ok = get_provider(settings).ping()
    except ProviderError:
        ok = False
    result = (ok, int((time.monotonic() - started) * 1000))
    cache.set(key, list(result), PING_CACHE_SECONDS)
    return result
