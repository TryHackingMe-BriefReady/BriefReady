export type FindingStatus = "confirmed" | "unclear" | "missing" | "conflicting";
export type PriorityLevel = "critical" | "important" | "optional";
export type ResolutionState = "open" | "resolved" | "deferred";
export type QuestionStatus = "not_sent" | "sent" | "answered";
export type ProvenanceType =
  | "quote_backed"
  | "developer_confirmed"
  | "edited_by_user"
  | "to_be_confirmed";

export interface Quote {
  text: string;
  start: number;
  end: number;
  verified: boolean;
  match?: "exact" | "folded";
  /** 1 = original request (locked baseline); 2+ = a later client reply. */
  version?: number;
}

export interface Resolution {
  state: ResolutionState;
  answer?: string | null;
  resolved_at?: string | null;
  /** "client_reply" = resolved automatically from a verified quote in a client reply. */
  source?: "developer" | "client_reply";
  reply_version?: number | null;
}

export interface Finding {
  id: string;
  dimension: string;
  area: string;
  status: FindingStatus;
  statement: string;
  quotes: Quote[];
  note?: string | null;
  priority?: PriorityLevel | null;
  resolution: Resolution;
  kb_id?: string | null;
  edited_by_user: boolean;
  evidence_strength?: "strong" | "review";
  evidence_flags?: string[];
  /** 1 = found in the original request; 2+ = introduced by a client reply. */
  origin_version?: number;
  client_confirmed?: boolean;
}

export interface RecommendedItem {
  id: string;
  kb_id: string;
  dimension: string;
  area: string;
  label: string;
  priority: PriorityLevel;
  question: string;
  source_label: string;
  included_in_questions: boolean;
  dismissed: boolean;
}

export interface DependencyHint {
  id: string;
  trigger_kb_id: string;
  trigger_label: string;
  missing_kb_ids: string[];
  missing_labels: string[];
  message: string;
}

export interface DeliverableItem {
  id: string;
  text: string;
  source_finding_id?: string | null;
  origin: "confirmed_quote" | "developer_confirmed" | "user_added";
  checked: boolean;
  pending_note?: string | null;
}

export interface QuestionItem {
  id: string;
  priority: PriorityLevel;
  dimension: string;
  area: string;
  question: string;
  source_finding_id?: string | null;
  source_kb_id?: string | null;
  quotes: string[];
  included: boolean;
  from_baseline: boolean;
  status?: QuestionStatus;
}

export interface BriefSection {
  title: string;
  content: string;
  provenance: ProvenanceType;
  edited_by_user: boolean;
}

export interface BriefSections {
  overview: BriefSection;
  objective: BriefSection;
  users_roles: BriefSection;
  confirmed_requirements: BriefSection;
  unclear_items: BriefSection;
  missing_decisions: BriefSection;
  developer_confirmed_answers: BriefSection;
  deliverables: BriefSection;
  timeline: BriefSection;
  budget: BriefSection;
  definition_of_done: BriefSection;
  out_of_scope_deferred: BriefSection;
}

export interface VerificationWarning {
  finding_id: string;
  statement: string;
  action: "downgraded_to_unclear" | "dropped" | "stripped_missing_quotes";
  bad_quotes: string[];
  message: string;
}

export interface ReadinessSignal {
  open_critical_count: number;
  open_conflict_count: number;
  open_unclear_count: number;
  open_missing_count: number;
  confirmed_count: number;
  resolved_count: number;
  status_label: string;
  ready_signal: "clarification_needed" | "review_warnings" | "no_critical_blockers";
}

export interface DimensionCoverage {
  dimension: string;
  label: string;
  area: string;
  confirmed: number;
  unclear: number;
  conflicting: number;
  missing: number;
  resolved: number;
  dominant_status: "confirmed" | "unclear" | "conflicting" | "missing" | "resolved" | "none";
}

export interface AreaCoverage {
  area: string;
  dimensions: DimensionCoverage[];
}

export type DevFlowActor =
  | "Client"
  | "Developer"
  | "Client & Developer"
  | "System / QA";
export type DevFlowKind = "clarify" | "design" | "build" | "verify" | "launch";
export type DevFlowStatus = "confirmed" | "tbc" | "user_added";

export interface DevFlowNode {
  id: string;
  title: string;
  description: string;
  actor: DevFlowActor;
  kind: DevFlowKind;
  status: DevFlowStatus;
  x: number;
  y: number;
  source_finding_ids: string[];
  edited_by_user: boolean;
}

export interface DevFlowEdge {
  id: string;
  source: string;
  target: string;
  label: string;
}

export interface DevFlowGraph {
  nodes: DevFlowNode[];
  edges: DevFlowEdge[];
}

export interface DevPlanAssessment {
  is_uncertain: boolean;
  warning_title: string;
  reasons: string[];
  confirmed_count: number;
  open_blockers_count: number;
  sections: Array<{ title: string; body: string }>;
}

export interface ClassificationSummary {
  category: string;
  detected_category: string;
  project_type: string;
  objective: string;
  target_users: string[];
  confidence: number;
  category_overridden: boolean;
}

export interface AnalysisResponse {
  id: string;
  original_text: string;
  classification: ClassificationSummary;
  pipeline_status: string;
  pipeline_stage: string;
  pipeline_step: number;
  pipeline_total_steps: number;
  error_message?: string | null;
  findings: Finding[];
  recommended: RecommendedItem[];
  dependency_hints: DependencyHint[];
  deliverables: DeliverableItem[];
  questions: QuestionItem[];
  brief: BriefSections;
  warnings: VerificationWarning[];
  readiness: ReadinessSignal;
  coverage: AreaCoverage[];
  dev_flow: DevFlowGraph;
  quotes_verified_count: number;
  quotes_total_count: number;
  notices?: string[];
  source?: "llm" | "cache";
  replies?: ReplyRecord[];
  pending_replies?: PendingShareReply[];
  current_version?: number;
  created_at: string;
  updated_at: string;
}

export type ReplyAnswerStatus = "answered" | "partial" | "unanswered";

export interface ReplyAnswerMatch {
  question_id: string;
  question: string;
  dimension: string;
  priority: PriorityLevel;
  finding_id?: string | null;
  kb_id?: string | null;
  status: ReplyAnswerStatus;
  answer_summary?: string | null;
  quote?: Quote | null;
  earlier_quotes: string[];
  note?: string | null;
}

export interface ReplyChange {
  finding_id: string;
  kind: "added" | "changed";
  dimension: string;
  area: string;
  status: FindingStatus;
  statement: string;
  quote: Quote;
  scope_growth: boolean;
  before_statement?: string | null;
  before_quotes: string[];
  before_version?: number | null;
}

export interface ReplyContradiction {
  finding_id: string;
  kind: "within_reply" | "against_earlier";
  statement: string;
  quotes: Quote[];
  earlier_finding_id?: string | null;
  earlier_statement?: string | null;
  earlier_quotes: string[];
}

export interface ReadinessSnapshot {
  status_label: string;
  ready_signal: "clarification_needed" | "review_warnings" | "no_critical_blockers";
  confirmed_count: number;
  open_critical_count: number;
  open_conflict_count: number;
  open_unclear_count: number;
  open_missing_count: number;
}

export interface ScopeDiffSummary {
  added_count: number;
  changed_count: number;
  answered_count: number;
  partial_count: number;
  contradiction_count: number;
  scope_growth_count: number;
  open_questions_before: number;
  open_questions_after: number;
  readiness_before: ReadinessSnapshot;
  readiness_after: ReadinessSnapshot;
}

export interface PendingReplyAnswer {
  question_id: string;
  question: string;
  answer: string;
}

export interface PendingShareReply {
  id: string;
  share_token: string;
  answers: PendingReplyAnswer[];
  extra: string;
  reply_text: string;
  created_at: string;
}

export interface ReplyRecord {
  id: string;
  version: number;
  reply_text: string;
  created_at: string;
  summary: ScopeDiffSummary;
  answers: ReplyAnswerMatch[];
  changes: ReplyChange[];
  contradictions: ReplyContradiction[];
  notices: string[];
}

export interface BaselineResponse {
  analysis_id: string;
  original_text: string;
  findings: Finding[];
  questions: QuestionItem[];
  readiness: ReadinessSnapshot;
  locked: boolean;
  reply_count: number;
}

export interface ProgressResponse {
  id: string;
  pipeline_status: string;
  pipeline_stage: string;
  pipeline_step: number;
  pipeline_total_steps: number;
  error_message?: string | null;
}

export interface CategoryInfo {
  id: string;
  name: string;
  description: string;
  entry_count: number;
}

export interface FindingPatchPayload {
  id: string;
  statement?: string;
  note?: string | null;
  priority?: PriorityLevel;
  resolution?: Resolution;
  delete?: boolean;
}

export interface AnalysisPatchPayload {
  category_override?: string;
  finding_patches?: FindingPatchPayload[];
  brief_patches?: Record<string, { content: string }>;
  deliverables?: DeliverableItem[];
  questions?: QuestionItem[];
  recommended?: RecommendedItem[];
  dev_flow?: DevFlowGraph;
}

export interface AnalysisListItem {
  id: string;
  original_text_preview: string;
  category: string;
  project_type: string;
  confidence: number;
  pipeline_status: string;
  ready_signal: "clarification_needed" | "review_warnings" | "no_critical_blockers";
  status_label: string;
  quotes_verified_count: number;
  quotes_total_count: number;
  open_critical_count: number;
  open_conflict_count: number;
  created_at: string;
  updated_at: string;
}

export interface TextExtractResponse {
  filename: string;
  text: string;
  char_count: number;
  truncated: boolean;
}
