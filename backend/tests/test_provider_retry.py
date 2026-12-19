"""Tests for LLM provider adapter retry-on-validation-error and error/timeout handling."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.pipeline.schemas_llm import (
    LLMClassificationOutput,
    LLMExtractionOutput,
    LLMKBComparisonOutput,
    LLMQuestionsOutput,
)
from app.providers.base import LLMProvider, LLMTimeoutError, LLMValidationError
from app.providers.gemini_provider import (
    _should_omit_temperature,
    strip_unsupported_gemini_schema_keys,
    unwrap_provider_exception,
)


class _DummySchema(BaseModel):
    count: int


class _FlakyProvider(LLMProvider):
    def __init__(self, responses: list[str]) -> None:
        self._responses = responses
        self.calls: list[str] = []

    def _complete_raw(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[_DummySchema],
        step_name: str,
        temperature: float,
        timeout_seconds: float,
    ) -> str:
        assert temperature <= 0.2
        self.calls.append(user_prompt)
        return self._responses.pop(0)


class _TimeoutProvider(LLMProvider):
    def _complete_raw(self, **kwargs) -> str:
        raise LLMTimeoutError("Simulated timeout")


def test_provider_retries_once_with_validation_error_and_succeeds() -> None:
    provider = _FlakyProvider(['{"count": "not_an_int"}', '{"count": 3}'])
    out = provider.generate_json(
        system_prompt="sys",
        user_prompt="usr",
        schema=_DummySchema,
        step_name="test_step",
        temperature=0.9,  # should be clamped <= 0.2
    )
    assert out.count == 3
    assert len(provider.calls) == 2
    assert "RETRY NOTICE" in provider.calls[1]


def test_provider_raises_after_second_invalid_response() -> None:
    provider = _FlakyProvider(["not json", "{bad json"])
    with pytest.raises(LLMValidationError, match="could not be read"):
        provider.generate_json(
            system_prompt="sys",
            user_prompt="usr",
            schema=_DummySchema,
            step_name="test_step",
        )


def test_provider_propagates_timeout_error() -> None:
    provider = _TimeoutProvider()
    with pytest.raises(LLMTimeoutError):
        provider.generate_json(
            system_prompt="sys",
            user_prompt="usr",
            schema=_DummySchema,
            step_name="test_step",
        )


def test_gemini_schema_strips_additional_properties() -> None:
    from types import SimpleNamespace
    from google.genai import _transformers

    fake_client = SimpleNamespace(vertexai=False)
    for model_cls in (
        LLMClassificationOutput,
        LLMExtractionOutput,
        LLMKBComparisonOutput,
        LLMQuestionsOutput,
    ):
        cleaned = strip_unsupported_gemini_schema_keys(model_cls.model_json_schema())
        wire_schema = _transformers.t_schema(fake_client, cleaned)
        dumped = wire_schema.model_dump(exclude_none=True)
        assert "additional_properties" not in str(dumped)


def test_unwrap_retry_error_and_temperature_flag() -> None:
    inner = RuntimeError("404 NOT_FOUND: model not found")
    fake_retry_err = SimpleNamespace(
        last_attempt=SimpleNamespace(exception=lambda: inner)
    )
    assert unwrap_provider_exception(fake_retry_err) is inner  # type: ignore[arg-type]
    assert _should_omit_temperature("gemini-3.5-flash-lite") is True
    assert _should_omit_temperature("gemini-3.8-flash") is True
    assert _should_omit_temperature("gemini-2.0-flash") is False
