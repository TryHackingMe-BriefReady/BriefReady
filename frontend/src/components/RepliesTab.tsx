import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  Inbox,
  Loader2,
  Lock,
  MessageSquarePlus,
  MessageSquareReply,
  Quote as QuoteIcon,
  Sparkles,
} from "lucide-react";
import { SAMPLE_CLIENT_REPLY } from "../samples";
import { EmptyState } from "./EmptyState";
import type { AnalysisResponse, PendingShareReply, ReplyRecord } from "../types";
import {
  buildDiffChips,
  buildReplySegments,
  formatDiffLine,
  groupAnswersByQuote,
  readinessDelta,
  type DiffTone,
  type ReplySpanKind,
} from "../utils/replyDiff";

const MAX_REPLY_CHARS = 5000;
const MAX_REPLIES = 5;

interface RepliesTabProps {
  analysis: AnalysisResponse;
  submitting: boolean;
  error: string | null;
  onSubmit: (text: string) => Promise<boolean>;
  onClearError: () => void;
  onCopied: (message: string) => void;
  analysingPendingId?: string | null;
  pendingError?: string | null;
  onAnalysePending?: (submissionId: string) => Promise<void>;
  onClearPendingError?: () => void;
  /** Ids of client-link replies already opened; anything else counts as new. */
  readReplyIds?: Set<string>;
  onReadPending?: (submissionId: string) => void;
}

const TONE_CLASS: Record<DiffTone, string> = {
  good: "border-[#b7e1cc] bg-[#d8f0e4] text-[#0f5132] dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200",
  info: "border-sky-200 bg-sky-50 text-sky-900 dark:border-sky-800 dark:bg-sky-950/40 dark:text-sky-200",
  warn: "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200",
  bad: "border-[#f5c6c2] bg-[#fdecea] text-[#b42318] dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200",
  neutral: "border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200",
};

const SEGMENT_CLASS: Record<ReplySpanKind, string> = {
  answer: "bg-[#d8f0e4] text-[#0f5132] border-b-2 border-[#0e7c7b]",
  added: "bg-amber-100 text-amber-950 border-b-2 border-amber-500",
  changed: "bg-orange-100 text-orange-950 border-b-2 border-orange-500",
  contradiction:
    "bg-[#fdecea] text-[#b42318] underline decoration-wavy decoration-[#b42318] underline-offset-4",
};

const Q: React.FC<{ children: React.ReactNode; tone?: "v1" | "v2" }> = ({
  children,
  tone = "v2",
}) => (
  <blockquote
    className={`flex items-start gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs italic ${
      tone === "v1"
        ? "border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        : "border-amber-200 bg-amber-50 text-amber-950 dark:border-amber-800 dark:bg-amber-950/30 dark:text-amber-100"
    }`}
  >
    <QuoteIcon className="mt-0.5 h-3 w-3 shrink-0 opacity-60" aria-hidden="true" />
    <span>“{children}”</span>
  </blockquote>
);

const SideBySide: React.FC<{
  leftLabel: string;
  left: React.ReactNode;
  rightLabel: string;
  right: React.ReactNode;
}> = ({ leftLabel, left, rightLabel, right }) => (
  <div className="grid gap-2 sm:grid-cols-[1fr_auto_1fr] sm:items-start">
    <div className="space-y-1">
      <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
        {leftLabel}
      </p>
      {left}
    </div>
    <ArrowRight
      className="mt-5 hidden h-4 w-4 text-slate-400 sm:block"
      aria-hidden="true"
    />
    <div className="space-y-1">
      <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
        {rightLabel}
      </p>
      {right}
    </div>
  </div>
);

const SectionTitle: React.FC<{ children: React.ReactNode; count?: number }> = ({
  children,
  count,
}) => (
  <h4 className="mt-4 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
    {children}
    {count !== undefined && (
      <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
        {count}
      </span>
    )}
  </h4>
);

const ReplyCard: React.FC<{
  reply: ReplyRecord;
  onCopied: (message: string) => void;
}> = ({ reply, onCopied }) => {
  const s = reply.summary;
  const chips = buildDiffChips(s);
  const delta = readinessDelta(s.readiness_before, s.readiness_after);
  const answered = groupAnswersByQuote(reply.answers, "answered");
  const partial = groupAnswersByQuote(reply.answers, "partial");
  const unanswered = reply.answers.filter((a) => a.status === "unanswered");
  const segments = useMemo(
    () =>
      buildReplySegments(
        reply.reply_text,
        reply.answers,
        reply.changes,
        reply.contradictions
      ),
    [reply]
  );

  const copyLine = async () => {
    try {
      await navigator.clipboard.writeText(
        `Client reply v${reply.version}: ${formatDiffLine(s)}`
      );
      onCopied("Scope diff copied");
    } catch {
      onCopied("Could not copy. Select the text manually.");
    }
  };

  return (
    <article
      aria-label={`Client reply version ${reply.version}`}
      className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-700 dark:bg-slate-900"
    >
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="rounded-full bg-[#14213d] px-2.5 py-0.5 text-[11px] font-semibold text-white">
            Reply v{reply.version}
          </span>
          <span className="text-[11px] text-slate-500">
            {new Date(reply.created_at).toLocaleString()}
          </span>
        </div>
        <button
          type="button"
          onClick={copyLine}
          className="inline-flex h-7 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        >
          <Copy className="h-3 w-3" aria-hidden="true" />
          Copy summary
        </button>
      </header>

      {/* Scope Diff Summary */}
      <section aria-label="Scope diff summary" className="mt-3">
        <div className="flex flex-wrap gap-1.5">
          {chips.length === 0 ? (
            <span
              className={`rounded-full border px-2.5 py-1 text-xs font-medium ${TONE_CLASS.neutral}`}
            >
              No change to the agreed scope detected
            </span>
          ) : (
            chips.map((c) => (
              <span
                key={c.key}
                className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${TONE_CLASS[c.tone]}`}
              >
                {c.label}
              </span>
            ))
          )}
          <span
            className={`rounded-full border px-2.5 py-1 text-xs font-medium ${TONE_CLASS.neutral}`}
          >
            {s.open_questions_before} → {s.open_questions_after} open questions
          </span>
        </div>
        {s.scope_growth_count > 0 && (
          <p
            role="note"
            className="mt-2 flex items-start gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-950 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-100"
          >
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>
              <strong>Possible scope growth:</strong> {s.scope_growth_count} new
              requirement{s.scope_growth_count === 1 ? "" : "s"} appeared that were not in
              version 1. Agree whether they are in scope before quoting.
            </span>
          </p>
        )}
        <p className="mt-2 text-[11px] text-slate-600 dark:text-slate-300">
          <span className="font-semibold">Readiness: </span>
          {delta.changed ? (
            <>
              {delta.before} <span aria-hidden="true">→</span> <strong>{delta.after}</strong>
            </>
          ) : (
            <>{delta.after} (unchanged)</>
          )}
        </p>
      </section>

      {/* Answered questions */}
      {answered.length > 0 && (
        <>
          <SectionTitle count={answered.reduce((n, g) => n + g.answers.length, 0)}>
            Questions answered
          </SectionTitle>
          <ul className="mt-2 space-y-2">
            {answered.map((g) => (
              <li
                key={`${g.start}-${g.end}`}
                className="rounded-lg border border-[#b7e1cc] bg-[#f3fbf7] p-3 dark:border-emerald-900 dark:bg-emerald-950/20"
              >
                <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-[#0f5132] dark:text-emerald-200">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Resolved with verified quote
                </div>
                <SideBySide
                  leftLabel="What we asked"
                  left={
                    <ul className="space-y-1 text-xs text-slate-800 dark:text-slate-100">
                      {g.answers.map((a) => (
                        <li key={a.question_id}>
                          {a.question}
                          {a.earlier_quotes.length > 0 && (
                            <span className="mt-1 block">
                              <Q tone="v1">{a.earlier_quotes[0]}</Q>
                            </span>
                          )}
                        </li>
                      ))}
                    </ul>
                  }
                  rightLabel={`Client replied (v${reply.version})`}
                  right={<Q>{g.quoteText}</Q>}
                />
              </li>
            ))}
          </ul>
        </>
      )}

      {/* New / changed */}
      {reply.changes.length > 0 && (
        <>
          <SectionTitle count={reply.changes.length}>New or changed in this reply</SectionTitle>
          <ul className="mt-2 space-y-2">
            {reply.changes.map((c) => (
              <li
                key={c.finding_id}
                className="rounded-lg border border-amber-200 bg-amber-50/60 p-3 dark:border-amber-800 dark:bg-amber-950/20"
              >
                <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
                  <span className="rounded-full border border-amber-300 bg-white px-2 py-0.5 text-[11px] font-semibold text-amber-900">
                    {c.kind === "changed" ? "Changed" : "New"}
                  </span>
                  <span className="text-[11px] text-slate-500">
                    {c.dimension.replace(/_/g, " ")}
                  </span>
                  {c.scope_growth && (
                    <span className="rounded-full border border-amber-400 bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-950">
                      Possible scope growth
                    </span>
                  )}
                </div>
                {c.kind === "changed" ? (
                  <SideBySide
                    leftLabel={`Before (v${c.before_version ?? 1})`}
                    left={
                      <Q tone="v1">{c.before_quotes[0] ?? c.before_statement ?? ""}</Q>
                    }
                    rightLabel={`Now (v${reply.version})`}
                    right={<Q>{c.quote.text}</Q>}
                  />
                ) : (
                  <>
                    <p className="mb-1.5 text-xs font-medium text-slate-900 dark:text-slate-100">
                      {c.statement}
                    </p>
                    <SideBySide
                      leftLabel="Original request"
                      left={
                        <p className="text-xs italic text-slate-500">
                          Not mentioned in the original request.
                        </p>
                      }
                      rightLabel={`Client reply (v${reply.version})`}
                      right={<Q>{c.quote.text}</Q>}
                    />
                  </>
                )}
              </li>
            ))}
          </ul>
        </>
      )}

      {/* Contradictions */}
      {reply.contradictions.length > 0 && (
        <>
          <SectionTitle count={reply.contradictions.length}>Contradictions</SectionTitle>
          <ul className="mt-2 space-y-2">
            {reply.contradictions.map((c) => (
              <li
                key={c.finding_id}
                className="rounded-lg border border-[#f5c6c2] bg-[#fdf3f2] p-3 dark:border-rose-900 dark:bg-rose-950/20"
              >
                <p className="mb-1.5 flex items-start gap-1.5 text-xs font-semibold text-[#b42318] dark:text-rose-200">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  {c.statement}
                </p>
                {c.kind === "against_earlier" ? (
                  <SideBySide
                    leftLabel="Earlier"
                    left={
                      <div className="space-y-1">
                        {c.earlier_quotes.map((t) => (
                          <Q key={t} tone="v1">
                            {t}
                          </Q>
                        ))}
                      </div>
                    }
                    rightLabel={`Reply (v${reply.version})`}
                    right={
                      <div className="space-y-1">
                        {c.quotes.map((q) => (
                          <Q key={q.start}>{q.text}</Q>
                        ))}
                      </div>
                    }
                  />
                ) : (
                  <div className="space-y-1">
                    {c.quotes.map((q) => (
                      <Q key={q.start}>{q.text}</Q>
                    ))}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </>
      )}

      {/* Partial */}
      {partial.length > 0 && (
        <>
          <SectionTitle count={partial.reduce((n, g) => n + g.answers.length, 0)}>
            Partly answered, needs a follow-up
          </SectionTitle>
          <ul className="mt-2 space-y-2">
            {partial.map((g) => (
              <li
                key={`${g.start}-${g.end}`}
                className="rounded-lg border border-sky-200 bg-sky-50/60 p-3 dark:border-sky-900 dark:bg-sky-950/20"
              >
                <SideBySide
                  leftLabel="Still open"
                  left={
                    <ul className="space-y-0.5 text-xs text-slate-800 dark:text-slate-100">
                      {g.answers.map((a) => (
                        <li key={a.question_id}>{a.question}</li>
                      ))}
                    </ul>
                  }
                  rightLabel={`Client said (v${reply.version})`}
                  right={<Q>{g.quoteText}</Q>}
                />
              </li>
            ))}
          </ul>
        </>
      )}

      {unanswered.length > 0 && (
        <details className="mt-4 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800">
          <summary className="cursor-pointer font-semibold text-slate-700 dark:text-slate-200">
            {unanswered.length} question{unanswered.length === 1 ? "" : "s"} not answered by
            this reply
          </summary>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-slate-700 dark:text-slate-200">
            {unanswered.map((a) => (
              <li key={a.question_id}>
                {a.question}
                {a.note && <span className="block text-[11px] text-amber-800">{a.note}</span>}
              </li>
            ))}
          </ul>
        </details>
      )}

      {reply.notices.length > 0 && (
        <p
          role="status"
          className="mt-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
        >
          {reply.notices.join(" ")}
        </p>
      )}

      <details className="mt-3">
        <summary className="cursor-pointer text-xs font-semibold text-slate-700 dark:text-slate-200">
          Show the reply with highlights
        </summary>
        <p className="mt-2 whitespace-pre-wrap rounded-lg border border-slate-200 bg-white p-3 text-sm leading-relaxed text-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100">
          {segments.map((seg) =>
            seg.kind ? (
              <mark
                key={seg.start}
                className={`rounded px-0.5 ${SEGMENT_CLASS[seg.kind]}`}
              >
                {seg.text}
              </mark>
            ) : (
              <React.Fragment key={seg.start}>{seg.text}</React.Fragment>
            )
          )}
        </p>
        <p className="mt-1 flex flex-wrap gap-2 text-[10px] text-slate-500">
          <span className="rounded bg-[#d8f0e4] px-1">answer</span>
          <span className="rounded bg-amber-100 px-1">new</span>
          <span className="rounded bg-orange-100 px-1">changed</span>
          <span className="rounded bg-[#fdecea] px-1">contradiction</span>
        </p>
      </details>
    </article>
  );
};

const formatShortTime = (iso: string): string => {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
};

const summarizePendingReply = (item: PendingShareReply): string => {
  const parts: string[] = [];
  if (item.answers.length > 0) {
    parts.push(`${item.answers.length} answer${item.answers.length === 1 ? "" : "s"}`);
  }
  if (item.extra.trim()) {
    parts.push("extra note");
  }
  const time = formatShortTime(item.created_at);
  if (time) parts.push(time);
  return parts.join(" · ");
};

const PendingReplyCard: React.FC<{
  item: PendingShareReply;
  busy: boolean;
  disabled: boolean;
  onAnalyse?: (submissionId: string) => Promise<void>;
  unread?: boolean;
  onRead?: (submissionId: string) => void;
}> = ({ item, busy, disabled, onAnalyse, unread = false, onRead }) => {
  const [expanded, setExpanded] = useState(false);

  return (
    <article className="overflow-hidden rounded-xl border border-amber-300 bg-white shadow-sm dark:border-amber-800 dark:bg-slate-900">
      <div className="flex flex-wrap items-center justify-between gap-3 p-4">
        <button
          type="button"
          aria-expanded={expanded}
          onClick={() => {
            if (!expanded) onRead?.(item.id);
            setExpanded((v) => !v);
          }}
          className="group flex min-w-0 flex-1 items-start gap-2.5 rounded-lg text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0e7c7b]"
        >
          <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#fef3d2] text-[#7c5206] dark:bg-amber-950/60 dark:text-amber-200">
            <Inbox className="h-4 w-4" aria-hidden="true" />
          </span>
          <span className="min-w-0 flex-1">
            <span className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold text-[#14213d] group-hover:text-[#0e7c7b] dark:text-slate-100 dark:group-hover:text-teal-300">
                Reply from client link
              </span>
              {unread && (
                <span className="rounded-full bg-[#d9efed] px-2 py-0.5 text-[11px] font-semibold text-[#0a5f5e] dark:bg-teal-950/60 dark:text-teal-200">
                  New
                </span>
              )}
              <span className="rounded-full bg-[#fef3d2] px-2 py-0.5 text-[11px] font-medium text-[#7c5206] dark:bg-amber-950/60 dark:text-amber-200">
                Waiting to analyse
              </span>
            </span>
            <span className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300">
              <span>{summarizePendingReply(item)}</span>
              <span aria-hidden="true">·</span>
              <span className="inline-flex items-center gap-0.5 font-medium text-[#0e7c7b] dark:text-teal-300">
                {expanded ? "Hide reply" : "Click to read"}
                {expanded ? (
                  <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                )}
              </span>
            </span>
          </span>
        </button>

        {onAnalyse && (
          <button
            type="button"
            disabled={busy || disabled}
            onClick={() => void onAnalyse(item.id)}
            className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-lg bg-[#0e7c7b] px-3.5 text-xs font-semibold text-white hover:bg-[#0a5f5e] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {busy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {busy ? "Analysing…" : "Analyse"}
          </button>
        )}
      </div>

      {expanded && (
        <div className="space-y-2.5 border-t border-amber-200/80 bg-[#f4f3ee]/60 p-4 dark:border-amber-900/60 dark:bg-slate-950/40">
          {item.answers.map((ans) => (
            <div
              key={ans.question_id}
              className="rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-700 dark:bg-slate-900"
            >
              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                {ans.question}
              </p>
              <p className="mt-1 whitespace-pre-wrap text-sm text-slate-900 dark:text-slate-100">
                {ans.answer}
              </p>
            </div>
          ))}
          {item.extra.trim() && (
            <div className="rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-700 dark:bg-slate-900">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                Anything else added or corrected
              </p>
              <p className="mt-1 whitespace-pre-wrap text-sm text-slate-900 dark:text-slate-100">
                {item.extra}
              </p>
            </div>
          )}
          <p className="text-[11px] text-slate-600 dark:text-slate-400">
            Click <strong>Analyse</strong> to check these answers against the locked original request and update findings.
          </p>
        </div>
      )}
    </article>
  );
};

export const RepliesTab: React.FC<RepliesTabProps> = ({
  analysis,
  submitting,
  error,
  onSubmit,
  onClearError,
  onCopied,
  analysingPendingId = null,
  pendingError = null,
  onAnalysePending,
  onClearPendingError,
  readReplyIds,
  onReadPending,
}) => {
  const [text, setText] = useState("");
  const replies = analysis.replies ?? [];
  const pendingReplies = analysis.pending_replies ?? [];
  const isUnread = (id: string) => !!readReplyIds && !readReplyIds.has(id);
  const unreadPending = pendingReplies.filter((p) => isUnread(p.id)).length;
  const atLimit = replies.length >= MAX_REPLIES;
  const tooLong = text.length > MAX_REPLY_CHARS;
  const canSubmit = !submitting && !atLimit && !tooLong && text.trim().length > 0;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canSubmit) return;
    const ok = await onSubmit(text);
    if (ok) setText("");
  };

  return (
    <div className="space-y-4">
      {pendingReplies.length > 0 && (
        <section
          aria-label="Incoming replies from client link"
          className="space-y-2.5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 px-0.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              Received from client link ({pendingReplies.length})
              {unreadPending > 0 && (
                <span className="ml-1.5 text-[#0a5f5e] dark:text-teal-300">
                  {"\u00b7"} {unreadPending} new
                </span>
              )}
            </h3>
            <span className="text-[11px] text-slate-500 dark:text-slate-400">
              Click a reply to read it before analysing
            </span>
          </div>
          {pendingError && (
            <div
              role="alert"
              className="flex items-start justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-900 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-200"
            >
              <span>{pendingError}</span>
              {onClearPendingError && (
                <button
                  type="button"
                  onClick={onClearPendingError}
                  className="shrink-0 font-semibold underline"
                >
                  Dismiss
                </button>
              )}
            </div>
          )}
          {pendingReplies.map((item) => (
            <PendingReplyCard
              key={item.id}
              item={item}
              unread={isUnread(item.id)}
              onRead={onReadPending}
              busy={analysingPendingId === item.id}
              disabled={atLimit || (analysingPendingId !== null && analysingPendingId !== item.id)}
              onAnalyse={onAnalysePending}
            />
          ))}
        </section>
      )}

      <section
        aria-label="Version 1 baseline"
        className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-700 dark:bg-slate-900"
      >
        <div className="flex items-start gap-2">
          <Lock className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" aria-hidden="true" />
          <div className="min-w-0">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              Client replies
              <span className="ml-2 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                Original request · locked
              </span>
            </h3>
            <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
              The original request and its findings never change. When the client answers,
              paste their message here. Each answer must be a verbatim quote from the reply
              before it resolves a question, and anything new is flagged as a scope change.
            </p>
          </div>
        </div>

        <form onSubmit={submit} className="mt-3 space-y-2">
          <label
            htmlFor="client-reply-input"
            className="block text-xs font-semibold text-slate-700 dark:text-slate-200"
          >
            Paste the client’s reply
          </label>
          <textarea
            id="client-reply-input"
            name="clientReply"
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              if (error) onClearError();
            }}
            rows={5}
            disabled={submitting || atLimit}
            placeholder="e.g., Thanks! Our budget is $3000 and we want to launch by 12 March…"
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-[#0e7c7b] focus:outline-none focus:ring-2 focus:ring-[#b3d5d4] disabled:opacity-60 dark:border-slate-600 dark:bg-slate-950 dark:text-slate-100"
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span
              className={`text-[11px] ${tooLong ? "font-semibold text-rose-700" : "text-slate-500"}`}
            >
              {text.length}/{MAX_REPLY_CHARS} characters
            </span>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={submitting || atLimit}
                onClick={() => setText(SAMPLE_CLIENT_REPLY)}
                className="inline-flex h-8 items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                Use sample reply
              </button>
              <button
                type="submit"
                disabled={!canSubmit}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#14213d] px-3.5 text-xs font-semibold text-white hover:bg-[#1c2f55] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {submitting ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                {submitting ? "Analysing reply…" : "Analyse client reply"}
              </button>
            </div>
          </div>
          {atLimit && (
            <p className="text-xs text-amber-800">
              This brief already has {MAX_REPLIES} replies. Start a new analysis for further
              changes.
            </p>
          )}
          {error && (
            <p
              role="alert"
              className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-900"
            >
              {error}
            </p>
          )}
        </form>
      </section>

      {replies.length === 0 ? (
        pendingReplies.length === 0 ? (
          <EmptyState
            icon={MessageSquareReply}
            title="No replies yet"
            hint="Send your questions, then paste the client’s answer above. You will see what it settles, what is new and what contradicts the original request."
          />
        ) : null
      ) : (
        [...replies]
          .sort((a, b) => b.version - a.version)
          .map((r) => <ReplyCard key={r.id} reply={r} onCopied={onCopied} />)
      )}
    </div>
  );
};