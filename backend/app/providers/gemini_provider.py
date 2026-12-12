"""Google Gemini provider using the official google-genai SDK."""

from __future__ import annotations
import os

import os
import threading
import time
from typing import Any, TypeVar

from pydantic import BaseModel

from app.providers.base import (
    LLMProvider,
    LLMProviderError,
    LLMQuotaError,
    LLMTimeoutError,
)

T = TypeVar("T", bound=BaseModel)

FALLBACK_FLASH_MODEL = "gemini-3.5-flash-lite"
# Sibling model used for 503 retries. Larger "flash" models have much smaller free-tier daily
# quotas than flash-lite; set LLM_SECONDARY_MODEL="" to retry on the primary model only.
SECONDARY_FLASH_MODEL = (
    os.getenv("LLM_SECONDARY_MODEL", "gemini-3.8-flash").strip() or FALLBACK_FLASH_MODEL
)


def strip_unsupported_gemini_schema_keys(node: Any) -> Any:
    """Recursively remove JSON Schema keys unsupported by the Gemini Developer API."""
    if isinstance(node, dict):
        return {
            k: strip_unsupported_gemini_schema_keys(v)
            for k, v in node.items()
            if k not in ("additionalProperties", "additional_properties")
        }
    if isinstance(node, list):
        return [strip_unsupported_gemini_schema_keys(item) for item in node]
    return node


def unwrap_provider_exception(exc: Exception) -> Exception:
    """Unwrap tenacity.RetryError raised internally by google-genai so real HTTP errors show."""
    last_attempt = getattr(exc, "last_attempt", None)
    if last_attempt is not None and callable(getattr(last_attempt, "exception", None)):
        inner = last_attempt.exception()
        if isinstance(inner, Exception):
            return inner
    return exc


def _should_omit_temperature(model: str) -> bool:
    """Gemini 3.5 Flash-Lite / 3.6+ deprecated sampling parameters like temperature."""
    low = model.lower()
    return low.startswith("gemini-3.") or low.startswith("gemini-4")


class GeminiLLMProvider(LLMProvider):
    """Thin adapter around google-genai for structured JSON calls."""

    def __init__(self, api_key: str, model: str = FALLBACK_FLASH_MODEL) -> None:
        if not api_key:
            raise LLMProviderError(
                "LLM_API_KEY is not configured on the server for provider 'gemini'."
            )
        self.api_key = api_key
        self.model = model
        self._client: Any = None
        self._client_timeout_ms: int | None = None
        self._client_lock = threading.Lock()

    def _get_client(self, timeout_seconds: float):
        from google import genai
        from google.genai import types

        timeout_ms = int(timeout_seconds * 1000)
        with self._client_lock:
            if self._client is None or self._client_timeout_ms != timeout_ms:
                self._client = genai.Client(
                    api_key=self.api_key,
                    http_options=types.HttpOptions(timeout=timeout_ms),
                )
                self._client_timeout_ms = timeout_ms
            return self._client

    def _invoke_once(
        self,
        *,
        model_name: str,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
        temperature: float,
        timeout_seconds: float,
    ) -> str:
        from google.genai import types

        client = self._get_client(timeout_seconds)
        config_kwargs: dict[str, Any] = {
            "system_instruction": system_prompt,
            "response_mime_type": "application/json",
            "response_schema": strip_unsupported_gemini_schema_keys(
                schema.model_json_schema()
            ),
        }
        if not _should_omit_temperature(model_name):
            config_kwargs["temperature"] = min(max(temperature, 0.0), 0.2)

        response = client.models.generate_content(
            model=model_name,
            contents=user_prompt,
            config=types.GenerateContentConfig(**config_kwargs),
        )
        return getattr(response, "text", None) or ""

    def _complete_raw(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
        step_name: str,
        temperature: float,
        timeout_seconds: float,
    ) -> str:
        try:
            from google import genai  # noqa: F401
        except ImportError as exc:
            raise LLMProviderError(
                "google-genai package is not installed on the server."
            ) from exc

        active_model = self.model
        for attempt in range(3):
            try:
                text = self._invoke_once(
                    model_name=active_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    schema=schema,
                    temperature=temperature,
                    timeout_seconds=timeout_seconds,
                )
                if not text:
                    raise LLMProviderError(
                        f"Gemini returned an empty response during '{step_name}'."
                    )
                return text
            except LLMProviderError:
                raise
            except TimeoutError as exc:
                raise LLMTimeoutError(
                    f"Gemini request timed out during '{step_name}' after {timeout_seconds}s."
                ) from exc
            except Exception as exc:
                root_exc = unwrap_provider_exception(exc)
                msg = str(root_exc)
                low_msg = msg.lower()

                if "timeout" in low_msg or "timed out" in low_msg:
                    raise LLMTimeoutError(
                        f"Gemini request timed out during '{step_name}': {msg}"
                    ) from root_exc
                # Per-DAY free-tier quota: waiting seconds cannot help, so fail fast with a
                # friendly message instead of burning the request timeout on retries.
                compact = low_msg.replace(" ", "").replace("_", "")
                if ("429" in msg or "resource_exhausted" in low_msg) and "perday" in compact:
                    raise LLMQuotaError(
                        "The AI service's daily free quota for this demo is used up "
                        "(it resets at midnight Pacific time). Sample requests still load "
                        "instantly, or please try again later."
                    ) from root_exc

                # Per-DAY free-tier quota: waiting seconds cannot help, so fail fast with a
                # friendly message instead of burning the request timeout on retries.
                compact = low_msg.replace(" ", "").replace("_", "")
                if ("429" in msg or "resource_exhausted" in low_msg) and "perday" in compact:
                    raise LLMQuotaError(
                        "The AI service's daily free quota for this demo is used up "
                        "(it resets at midnight Pacific time). Sample requests still load "
                        "instantly, or please try again later."
                    ) from root_exc

                # If deprecated model returns 404, fall back once to current Free Tier Flash-Lite
                if (
                    attempt < 2
                    and ("404" in msg or "not_found" in low_msg or "not found" in low_msg)
                    and active_model != FALLBACK_FLASH_MODEL
                ):
                    active_model = FALLBACK_FLASH_MODEL
                    continue

                # Transient 503 high-demand / overloaded: brief backoff + try sibling Free Tier model
                if attempt < 2 and (
                    "503" in msg
                    or "unavailable" in low_msg
                    or "high demand" in low_msg
                    or "overloaded" in low_msg
                ):
                    time.sleep(1.0 * (attempt + 1))
                    active_model = (
                        SECONDARY_FLASH_MODEL
                        if active_model == FALLBACK_FLASH_MODEL
                        else FALLBACK_FLASH_MODEL
                    )
                    continue

                # Gentle backoff on Free Tier 429 rate limits
                if attempt < 2 and (
                    "429" in msg
                    or "resource_exhausted" in low_msg
                    or "too many requests" in low_msg
                ):
                    time.sleep(2.0 * (attempt + 1))
                    continue

                if "429" in msg or "resource_exhausted" in low_msg:
                    raise LLMProviderError(
                        f"Gemini Free Tier rate limit reached during '{step_name}'. "
                        "Please wait ~15 seconds and click Retry, or switch LLM_PROVIDER=mock for offline testing."
                    ) from root_exc

                raise LLMProviderError(
                    f"Gemini API error during '{step_name}' ({active_model}): {msg}"
                ) from root_exc

        raise LLMProviderError(f"Gemini API call failed during '{step_name}'.")
