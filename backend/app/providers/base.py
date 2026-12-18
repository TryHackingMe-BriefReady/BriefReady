"""Base LLM provider adapter with schema validation, one retry, and clear errors."""

from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

logger = logging.getLogger(__name__)


class LLMProviderError(RuntimeError):
    """Base error raised when an LLM step cannot complete."""


class LLMQuotaError(LLMProviderError):
    """Daily provider quota exhausted: retrying now cannot succeed."""


class LLMTimeoutError(LLMProviderError):
    """Raised when the upstream LLM request exceeds the configured timeout."""


class LLMValidationError(LLMProviderError):
    """Raised when the LLM fails schema validation after one retry."""


def extract_json_payload(raw_text: str) -> str:
    """Strip accidental markdown code fences around JSON responses."""
    cleaned = raw_text.strip()
    fence_match = re.match(r"^```(?:json)?\s*\n(.*?)\n```$", cleaned, flags=re.DOTALL)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


class LLMProvider(ABC):
    """Abstract base class for JSON-only, schema-validated LLM providers."""

    @abstractmethod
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
        """Execute a single raw completion returning JSON text."""

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
        step_name: str,
        temperature: float = 0.1,
        timeout_seconds: float = 45.0,
    ) -> T:
        """Call provider and validate against schema, retrying once with the validation error."""
        safe_temp = min(max(temperature, 0.0), 0.2)
        last_error: str = ""
        current_prompt = user_prompt

        for attempt in range(2):
            raw_text = self._complete_raw(
                system_prompt=system_prompt,
                user_prompt=current_prompt,
                schema=schema,
                step_name=step_name,
                temperature=safe_temp,
                timeout_seconds=timeout_seconds,
            )
            try:
                payload = extract_json_payload(raw_text)
                parsed = json.loads(payload)
                return schema.model_validate(parsed)
            except (json.JSONDecodeError, ValidationError, ValueError) as exc:
                last_error = str(exc)
                if attempt == 0:
                    current_prompt = (
                        f"{user_prompt}\n\n"
                        f"[RETRY NOTICE — PREVIOUS OUTPUT INVALID]\n"
                        f"Your previous JSON failed validation with error:\n{last_error}\n"
                        f"Return ONLY valid JSON matching the required schema."
                    )

        logger.warning("LLM step %s returned invalid JSON after retry: %s", step_name, last_error)
        raise LLMValidationError(
            "The AI's answer could not be read this time. Please try again."
        )