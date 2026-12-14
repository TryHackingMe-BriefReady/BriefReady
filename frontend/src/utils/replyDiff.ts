import type {
  ReadinessSnapshot,
  ReplyAnswerMatch,
  ReplyChange,
  ReplyContradiction,
  ScopeDiffSummary,
} from "../types";

export type DiffTone = "good" | "info" | "warn" | "bad" | "neutral";

export interface DiffChip {
  key: string;
  label: string;
  tone: DiffTone;
}

function plural(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** The headline chips of a Scope Diff, e.g. "+2 new requirements added". Zero counts are hidden. */
export function buildDiffChips(s: ScopeDiffSummary): DiffChip[] {
  const chips: DiffChip[] = [];
  if (s.added_count > 0) {
    chips.push({
      key: "added",
      label: `+${plural(s.added_count, "new requirement")} added`,
      tone: s.scope_growth_count > 0 ? "warn" : "info",
    });
  }
  if (s.changed_count > 0) {
    chips.push({
      key: "changed",
      label: `${plural(s.changed_count, "value")} changed`,
      tone: "warn",
    });
  }
  if (s.answered_count > 0) {
    chips.push({
      key: "answered",
      label: `${plural(s.answered_count, "open question")} answered`,
      tone: "good",
    });
  }
  if (s.partial_count > 0) {
    chips.push({
      key: "partial",
      label: `${plural(s.partial_count, "question")} partly answered`,
      tone: "info",
    });
  }
  if (s.contradiction_count > 0) {
    chips.push({
      key: "contradiction",
      label: `${plural(s.contradiction_count, "new contradiction")} introduced`,
      tone: "bad",
    });
  }
  return chips;
}

/** One-line plain-text version of the Scope Diff for copying into a message to the client. */
export function formatDiffLine(s: ScopeDiffSummary): string {
  const chips = buildDiffChips(s).map((c) => c.label);
  if (chips.length === 0) return "No change to the agreed scope detected";
  return chips.join(" \u00b7 ");
}

export interface AnswerGroup {
  /** Verbatim text of the client's sentence. */
  quoteText: string;
  start: number;
  end: number;
  answers: ReplyAnswerMatch[];
}

/**
 * One client sentence often settles several questions (a budget statement answers every
 * budget question). Group answers by the exact quote so the user sees it once.
 */
export function groupAnswersByQuote(
  answers: ReplyAnswerMatch[],
  status: "answered" | "partial"
): AnswerGroup[] {
  const groups = new Map<string, AnswerGroup>();
  for (const a of answers) {
    if (a.status !== status || !a.quote) continue;
    const key = `${a.quote.start}:${a.quote.end}`;
    const existing = groups.get(key);
    if (existing) {
      existing.answers.push(a);
    } else {
      groups.set(key, {
        quoteText: a.quote.text,
        start: a.quote.start,
        end: a.quote.end,
        answers: [a],
      });
    }
  }
  return Array.from(groups.values()).sort((x, y) => x.start - y.start);
}

export type ReplySpanKind = "answer" | "added" | "changed" | "contradiction";

export interface ReplySegment {
  start: number;
  end: number;
  text: string;
  kind: ReplySpanKind | null;
}

const KIND_RANK: Record<ReplySpanKind, number> = {
  contradiction: 4,
  changed: 3,
  added: 2,
  answer: 1,
};

/** Split the reply text into plain and highlighted, non-overlapping segments. */
export function buildReplySegments(
  replyText: string,
  answers: ReplyAnswerMatch[],
  changes: ReplyChange[],
  contradictions: ReplyContradiction[]
): ReplySegment[] {
  const spans: Array<{ start: number; end: number; kind: ReplySpanKind }> = [];
  const push = (
    q: { start: number; end: number; verified?: boolean } | null | undefined,
    kind: ReplySpanKind
  ) => {
    if (q && q.verified && q.start >= 0 && q.end > q.start && q.end <= replyText.length) {
      spans.push({ start: q.start, end: q.end, kind });
    }
  };
  for (const a of answers) if (a.status === "answered") push(a.quote, "answer");
  for (const c of changes) push(c.quote, c.kind === "changed" ? "changed" : "added");
  for (const c of contradictions) for (const q of c.quotes) push(q, "contradiction");

  const cuts = new Set<number>([0, replyText.length]);
  for (const s of spans) {
    cuts.add(s.start);
    cuts.add(s.end);
  }
  const points = Array.from(cuts).sort((a, b) => a - b);
  const segments: ReplySegment[] = [];
  for (let i = 0; i < points.length - 1; i++) {
    const start = points[i];
    const end = points[i + 1];
    if (end <= start) continue;
    let kind: ReplySpanKind | null = null;
    for (const s of spans) {
      if (s.start <= start && s.end >= end) {
        if (kind === null || KIND_RANK[s.kind] > KIND_RANK[kind]) kind = s.kind;
      }
    }
    segments.push({ start, end, text: replyText.slice(start, end), kind });
  }
  return segments;
}

export interface ReadinessDelta {
  changed: boolean;
  before: string;
  after: string;
  criticalDelta: number;
  conflictDelta: number;
}

export function readinessDelta(
  before: ReadinessSnapshot,
  after: ReadinessSnapshot
): ReadinessDelta {
  return {
    changed: before.status_label !== after.status_label,
    before: before.status_label,
    after: after.status_label,
    criticalDelta: after.open_critical_count - before.open_critical_count,
    conflictDelta: after.open_conflict_count - before.open_conflict_count,
  };
}
