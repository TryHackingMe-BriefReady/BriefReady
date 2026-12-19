"""Pydantic v2 schemas for BriefReady pipeline, evidence rules, and API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

FindingStatus = Literal["confirmed", "unclear", "missing", "conflicting"]
PriorityLevel = Literal["critical", "important", "optional"]
ResolutionState = Literal["open", "resolved", "deferred"]
QuestionStatus = Literal["not_sent", "sent", "answered"]
ProvenanceType = Literal[
    "quote_backed", "developer_confirmed", "edited_by_user", "to_be_confirmed"
]

MAX_REQUEST_CHARS = 5000


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1)
    start: int = Field(default=-1)
    end: int = Field(default=-1)
    verified: bool = Field(default=False)
    match: Literal["exact", "folded"] = "exact"
    # 1 = the original request (locked baseline); 2+ = a later client reply.
    version: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def _validate_verified_offsets(self) -> "Quote":
        if self.verified:
            if self.start < 0 or self.end <= self.start:
                raise ValueError(
                    "Verified quotes must have valid offsets with 0 <= start < end."
                )
        return self


class Resolution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: ResolutionState = "open"
    answer: str | None = None
    resolved_at: datetime | None = None
    # "client_reply" = resolved automatically from a verified quote in a client reply.
    source: Literal["developer", "client_reply"] = "developer"
    reply_version: int | None = None

    @model_validator(mode="after")
    def _validate_resolution_answer(self) -> "Resolution":
        if self.state == "resolved" and (not self.answer or not self.answer.strip()):
            raise ValueError("Resolved findings must include a non-empty answer.")
        return self


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    dimension: str = Field(..., min_length=1)
    area: str = Field(..., min_length=1)
    status: FindingStatus
    statement: str = Field(..., min_length=1)
    quotes: list[Quote] = Field(default_factory=list)
    note: str | None = None
    priority: PriorityLevel | None = None
    resolution: Resolution = Field(default_factory=Resolution)
    kb_id: str | None = None
    edited_by_user: bool = False
    evidence_strength: Literal["strong", "review"] = "strong"
    evidence_flags: list[str] = Field(default_factory=list)
    # 1 = found in the original request; 2+ = introduced by a later client reply.
    origin_version: int = Field(default=1, ge=1)
    # True once the client has confirmed it through a share link.
    client_confirmed: bool = False

    @model_validator(mode="after")
    def _validate_evidence_rules(self) -> "Finding":
        if self.status == "missing":
            if self.quotes:
                raise ValueError("Findings with status 'missing' must have no quotes.")
        else:
            if len(self.quotes) < 1:
                raise ValueError(
                    f"Findings with status '{self.status}' must include at least one quote."
                )
        return self


class KBEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    dimension: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1)
    default_priority: PriorityLevel
    applies_when: str = Field(..., min_length=1)
    depends_on: list[str] = Field(default_factory=list)
    question: str = Field(..., min_length=1)


class RecommendedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    kb_id: str
    dimension: str
    area: str
    label: str
    priority: PriorityLevel
    question: str
    source_label: str = "suggested by the category baseline"
    included_in_questions: bool = True
    dismissed: bool = False


class DependencyHint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    trigger_kb_id: str
    trigger_label: str
    missing_kb_ids: list[str]
    missing_labels: list[str]
    message: str


class DeliverableItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    text: str = Field(..., min_length=1)
    source_finding_id: str | None = None
    origin: Literal["confirmed_quote", "developer_confirmed", "user_added"] = (
        "confirmed_quote"
    )
    checked: bool = False
    pending_note: str | None = None


class QuestionItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    priority: PriorityLevel
    dimension: str
    area: str
    question: str = Field(..., min_length=1)
    source_finding_id: str | None = None
    source_kb_id: str | None = None
    quotes: list[str] = Field(default_factory=list)
    included: bool = True
    from_baseline: bool = False
    status: QuestionStatus = "not_sent"


class BriefSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    content: str = "To be confirmed"
    provenance: ProvenanceType = "to_be_confirmed"
    edited_by_user: bool = False


class BriefSections(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overview: BriefSection
    objective: BriefSection
    users_roles: BriefSection
    confirmed_requirements: BriefSection
    unclear_items: BriefSection
    missing_decisions: BriefSection
    developer_confirmed_answers: BriefSection
    deliverables: BriefSection
    timeline: BriefSection
    budget: BriefSection
    definition_of_done: BriefSection
    out_of_scope_deferred: BriefSection


class VerificationWarning(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_id: str
    statement: str
    action: Literal["downgraded_to_unclear", "dropped", "stripped_missing_quotes"]
    bad_quotes: list[str]
    message: str


class ReadinessSignal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    open_critical_count: int = 0
    open_conflict_count: int = 0
    open_unclear_count: int = 0
    open_missing_count: int = 0
    confirmed_count: int = 0
    resolved_count: int = 0
    status_label: str
    ready_signal: Literal["clarification_needed", "review_warnings", "no_critical_blockers"]


class DimensionCoverage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension: str
    label: str
    area: str
    confirmed: int = 0
    unclear: int = 0
    conflicting: int = 0
    missing: int = 0
    resolved: int = 0
    dominant_status: Literal["confirmed", "unclear", "conflicting", "missing", "resolved", "none"]


class AreaCoverage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    area: str
    dimensions: list[DimensionCoverage]


DevFlowActor = Literal["Client", "Developer", "Client & Developer", "System / QA"]
DevFlowKind = Literal["clarify", "design", "build", "verify", "launch"]
DevFlowStatus = Literal["confirmed", "tbc", "user_added"]


class DevFlowNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    title: str = Field(..., min_length=1)
    description: str = ""
    actor: DevFlowActor = "Developer"
    kind: DevFlowKind = "build"
    status: DevFlowStatus = "tbc"
    x: float = 40.0
    y: float = 40.0
    source_finding_ids: list[str] = Field(default_factory=list)
    edited_by_user: bool = False


class DevFlowEdge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    source: str = Field(..., min_length=1)
    target: str = Field(..., min_length=1)
    label: str = ""


class DevFlowGraph(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nodes: list[DevFlowNode] = Field(default_factory=list)
    edges: list[DevFlowEdge] = Field(default_factory=list)


class DevPlanAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_uncertain: bool
    warning_title: str
    reasons: list[str]
    confirmed_count: int
    open_blockers_count: int
    sections: list[dict[str, str]]


class DevPlanExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm_uncertain: bool = False
    include_diagram: bool = True
    diagram_png_base64: str | None = None


class DiagramPdfExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diagram_png_base64: str = Field(..., min_length=1)


MAX_REPLY_CHARS = 5000
MAX_REPLIES_PER_ANALYSIS = 5

ReplyAnswerStatus = Literal["answered", "partial", "unanswered"]
ReplyChangeKind = Literal["added", "changed"]
ReplyContradictionKind = Literal["within_reply", "against_earlier"]


class ReplyAnswerMatch(BaseModel):
    """How one open v1 question fared against the client's reply."""

    model_config = ConfigDict(extra="forbid")

    question_id: str
    question: str
    dimension: str
    priority: PriorityLevel
    finding_id: str | None = None
    kb_id: str | None = None
    status: ReplyAnswerStatus
    # Short AI-written helper text. The authoritative evidence is the verified quote.
    answer_summary: str | None = None
    quote: Quote | None = None
    earlier_quotes: list[str] = Field(default_factory=list)
    note: str | None = None


class ReplyChange(BaseModel):
    """A requirement that is new (added) or different (changed) compared with v1."""

    model_config = ConfigDict(extra="forbid")

    finding_id: str
    kind: ReplyChangeKind
    dimension: str
    area: str
    status: FindingStatus
    statement: str
    quote: Quote
    scope_growth: bool = False
    before_statement: str | None = None
    before_quotes: list[str] = Field(default_factory=list)
    # Which version the earlier value came from (1 = original request, 2+ = a reply).
    before_version: int | None = None


class ReplyContradiction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_id: str
    kind: ReplyContradictionKind
    statement: str
    quotes: list[Quote] = Field(default_factory=list)
    earlier_finding_id: str | None = None
    earlier_statement: str | None = None
    earlier_quotes: list[str] = Field(default_factory=list)


class ReadinessSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status_label: str
    ready_signal: Literal["clarification_needed", "review_warnings", "no_critical_blockers"]
    confirmed_count: int = 0
    open_critical_count: int = 0
    open_conflict_count: int = 0
    open_unclear_count: int = 0
    open_missing_count: int = 0


class ScopeDiffSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    added_count: int = 0
    changed_count: int = 0
    answered_count: int = 0
    partial_count: int = 0
    contradiction_count: int = 0
    scope_growth_count: int = 0
    open_questions_before: int = 0
    open_questions_after: int = 0
    readiness_before: ReadinessSnapshot
    readiness_after: ReadinessSnapshot


class ReplyRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    version: int
    reply_text: str
    created_at: datetime
    summary: ScopeDiffSummary
    answers: list[ReplyAnswerMatch] = Field(default_factory=list)
    changes: list[ReplyChange] = Field(default_factory=list)
    contradictions: list[ReplyContradiction] = Field(default_factory=list)
    notices: list[str] = Field(default_factory=list)


class ReplyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reply_text: str

    @field_validator("reply_text")
    @classmethod
    def _validate_reply_text(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Client reply text cannot be empty.")
        if len(value) > MAX_REPLY_CHARS:
            raise ValueError(
                f"Client reply exceeds maximum length of {MAX_REPLY_CHARS} characters "
                f"(received {len(value)})."
            )
        return value


class BaselineResponse(BaseModel):
    """The locked version-1 state exactly as it was before any client reply."""

    model_config = ConfigDict(extra="forbid")

    analysis_id: str
    original_text: str
    findings: list[Finding]
    questions: list[QuestionItem]
    readiness: ReadinessSnapshot
    locked: bool
    reply_count: int


class AnalysisCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_text: str

    @field_validator("original_text")
    @classmethod
    def _validate_original_text(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Project request text cannot be empty.")
        if len(value) > MAX_REQUEST_CHARS:
            raise ValueError(
                f"Project request exceeds maximum length of {MAX_REQUEST_CHARS} characters "
                f"(received {len(value)})."
            )
        return value


class FindingPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    statement: str | None = None
    note: str | None = None
    priority: PriorityLevel | None = None
    resolution: Resolution | None = None
    delete: bool = False


class BriefSectionPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str


class AnalysisPatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_override: str | None = None
    finding_patches: list[FindingPatch] = Field(default_factory=list)
    brief_patches: dict[str, BriefSectionPatch] = Field(default_factory=dict)
    deliverables: list[DeliverableItem] | None = None
    questions: list[QuestionItem] | None = None
    recommended: list[RecommendedItem] | None = None
    dev_flow: DevFlowGraph | None = None


class ClassificationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str
    detected_category: str
    project_type: str
    objective: str
    target_users: list[str]
    confidence: float
    category_overridden: bool = False


class PendingReplyAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str
    question: str
    answer: str


class PendingShareReply(BaseModel):
    """A link-based client reply stored as-received until the engineer clicks Analyse."""

    model_config = ConfigDict(extra="forbid")

    id: str
    share_token: str
    answers: list[PendingReplyAnswer] = Field(default_factory=list)
    extra: str = ""
    reply_text: str
    created_at: datetime


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    original_text: str
    classification: ClassificationSummary
    pipeline_status: str
    pipeline_stage: str
    pipeline_step: int
    pipeline_total_steps: int
    error_message: str | None = None
    findings: list[Finding]
    recommended: list[RecommendedItem]
    dependency_hints: list[DependencyHint]
    deliverables: list[DeliverableItem]
    questions: list[QuestionItem]
    brief: BriefSections
    warnings: list[VerificationWarning]
    readiness: ReadinessSignal
    coverage: list[AreaCoverage]
    dev_flow: DevFlowGraph = Field(default_factory=DevFlowGraph)
    notices: list[str] = Field(default_factory=list)
    source: Literal["llm", "cache"] = "llm"
    quotes_verified_count: int
    quotes_total_count: int
    replies: list[ReplyRecord] = Field(default_factory=list)
    pending_replies: list[PendingShareReply] = Field(default_factory=list)
    current_version: int = 1
    created_at: datetime
    updated_at: datetime


class ProgressResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    pipeline_status: str
    pipeline_stage: str
    pipeline_step: int
    pipeline_total_steps: int
    error_message: str | None = None


class CategoryInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    description: str
    entry_count: int


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    provider: str
    database: str


class AnalysisListItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    original_text_preview: str
    category: str
    project_type: str
    confidence: float
    pipeline_status: str
    ready_signal: Literal["clarification_needed", "review_warnings", "no_critical_blockers"]
    status_label: str
    quotes_verified_count: int
    quotes_total_count: int
    open_critical_count: int
    open_conflict_count: int
    created_at: datetime
    updated_at: datetime


class TextExtractRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str = Field(..., min_length=1, max_length=255)
    content_base64: str = Field(..., min_length=1)


class TextExtractResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str
    text: str
    char_count: int
    truncated: bool = False
