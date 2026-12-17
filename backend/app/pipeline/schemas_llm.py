"""Strict Pydantic v2 schemas for each small focused LLM step."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LLMClassificationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(..., min_length=1)
    project_type: str = Field(..., min_length=1)
    objective: str = Field(..., min_length=1)
    target_users: list[str] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)


class LLMExtractedFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension: str = Field(..., min_length=1)
    status: Literal["confirmed", "unclear", "missing", "conflicting"]
    statement: str = Field(..., min_length=1)
    quotes: list[str] = Field(default_factory=list)
    note: str | None = None


class LLMExtractionOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    findings: list[LLMExtractedFinding] = Field(default_factory=list)


class LLMKBComparisonItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kb_id: str = Field(..., min_length=1)
    coverage: Literal["addressed", "partly_addressed", "not_addressed"]
    quote: str | None = None
    note: str | None = None


class LLMKBComparisonOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comparisons: list[LLMKBComparisonItem] = Field(default_factory=list)


class LLMReplyAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(..., min_length=1)
    status: Literal["answered", "partial", "unanswered"]
    answer_summary: str | None = None
    quote: str | None = None


class LLMReplyContradiction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_id: str = Field(..., min_length=1)
    explanation: str | None = None
    quote: str | None = None


class LLMReplyMatchOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[LLMReplyAnswer] = Field(default_factory=list)
    contradictions: list[LLMReplyContradiction] = Field(default_factory=list)


class LLMQuestionPhrase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_id: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)


class LLMQuestionsOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions: list[LLMQuestionPhrase] = Field(default_factory=list)
