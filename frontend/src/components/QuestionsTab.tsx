import React, { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Copy, Mail, MessageCircle, Pencil, Users, UserRound, X } from "lucide-react";
import type { PriorityLevel, QuestionItem, QuestionStatus } from "../types";
import { formatQuestionsForCopy } from "../utils/formatters";
import { PriorityBadge } from "./StatusBadges";
import { SharePanel } from "./SharePanel";

interface QuestionsTabProps {
  questions: QuestionItem[];
  onUpdateQuestions: (next: QuestionItem[]) => Promise<void>;
  analysisId?: string;
  onRefresh?: () => Promise<void>;
  onNotify?: (message: string) => void;
  onOpenReplies?: () => void;
}

/** Email button with a provider choice, so it works for Gmail users too (mailto: only opens a desktop mail app). */
function EmailMenu({ subject, body }: { subject: string; body: string }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const s = encodeURIComponent(subject);
  const b = encodeURIComponent(body);
  const options = [
    { label: "Gmail", href: `https://mail.google.com/mail/?view=cm&fs=1&su=${s}&body=${b}`, web: true },
    { label: "Outlook on the web", href: `https://outlook.office.com/mail/deeplink/compose?subject=${s}&body=${b}`, web: true },
    { label: "Default mail app", href: `mailto:?subject=${s}&body=${b}`, web: false },
  ];

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="menu"
        aria-expanded={open}
        className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100"
      >
        <Mail className="h-3.5 w-3.5" aria-hidden="true" /> Email
        <ChevronDown className="h-3 w-3" aria-hidden="true" />
      </button>
      {open && (
        <div
          role="menu"
          className="absolute left-0 z-20 mt-1 w-48 overflow-hidden rounded-lg border border-slate-200 bg-white py-1 shadow-lg dark:border-slate-600"
        >
          {options.map((o) => (
            <a
              key={o.label}
              role="menuitem"
              href={o.href}
              {...(o.web ? { target: "_blank", rel: "noopener noreferrer" } : {})}
              onClick={() => setOpen(false)}
              className="block px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              {o.label}
            </a>
          ))}
        </div>
      )}
    </div>
  );
}

const AUDIENCES = [
  {
    id: "client" as const,
    title: "To the client",
    hint: "A friendly message to paste into chat or email. Nothing internal.",
    Icon: UserRound,
  },
  {
    id: "team" as const,
    title: "For my team",
    hint: "A working list with priority, quotes and tags.",
    Icon: Users,
  },
];

const PRIORITY_GROUPS: Array<{ key: PriorityLevel; title: string; subtitle: string }> = [
  {
    key: "critical",
    title: "Critical — Needed Before Quoting",
    subtitle: "Resolves scope, budget, timeline, or contradictions.",
  },
  {
    key: "important",
    title: "Important — Needed for Design & Build",
    subtitle: "Clarifies user workflows, content ownership, and integrations.",
  },
  {
    key: "optional",
    title: "Optional — Nice to Confirm",
    subtitle: "Helpful polish or phase-2 boundaries.",
  },
];

export const QuestionsTab: React.FC<QuestionsTabProps> = ({
  questions,
  onUpdateQuestions,
  analysisId,
  onRefresh = async () => {},
  onNotify = () => {},
  onOpenReplies,
}) => {
  const [audience, setAudience] = useState<"client" | "team">("client");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState("");
  const [copied, setCopied] = useState(false);

  const previewText = formatQuestionsForCopy(questions, audience === "client" ? "client" : "internal");

  const handleCopy = async () => {
    await navigator.clipboard.writeText(previewText);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  };

  const toggleInclude = async (id: string) => {
    await onUpdateQuestions(
      questions.map((q) => (q.id === id ? { ...q, included: !q.included } : q))
    );
  };

  const saveQuestion = async (id: string) => {
    if (!editText.trim()) return;
    await onUpdateQuestions(
      questions.map((q) =>
        q.id === id ? { ...q, question: editText.trim() } : q
      )
    );
    setEditingId(null);
  };

  const updateQuestionStatus = async (id: string, status: QuestionStatus) => {
    await onUpdateQuestions(
      questions.map((q) => (q.id === id ? { ...q, status } : q))
    );
  };

  const selectedCount = questions.filter((q) => q.included).length;
  const holdBackCount = questions.length - selectedCount;

  const isClient = audience === "client";
  const sendLabel = isClient ? "Copy message" : "Copy team notes";
  const subject = "A few quick questions about your project";

  return (
    <div className="space-y-4">
      {/* One place to decide who this is for, see exactly what will be copied, and send it */}
      <section
        aria-label="Send these questions"
        className="rounded-xl border border-slate-200 bg-white p-4"
      >
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-900">Send these questions</h3>
          <p className="text-xs text-slate-600">
            {selectedCount} of {questions.length} ticked
            {holdBackCount > 0 ? ` · ${holdBackCount} held back` : ""}
          </p>
        </div>

        <div role="radiogroup" aria-label="Who is this for?" className="mt-3 grid grid-cols-2 gap-2">
          {AUDIENCES.map((a) => {
            const on = audience === a.id;
            return (
              <button
                key={a.id}
                type="button"
                role="radio"
                aria-checked={on}
                onClick={() => setAudience(a.id)}
                className={`rounded-xl border px-3 py-2.5 text-left transition ${
                  on
                    ? "border-[#0e7c7b] bg-[#ddf3f1]/70 ring-1 ring-[#0e7c7b] dark:bg-teal-950/40"
                    : "border-slate-200 bg-white hover:bg-slate-50"
                }`}
              >
                <span className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                  <a.Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {a.title}
                </span>
                <span className="mt-0.5 block text-xs text-slate-600">{a.hint}</span>
              </button>
            );
          })}
        </div>

        {/* The preview sits right under the choice, so a change is seen the moment it is made */}
        <div className="preview-panel mt-3 overflow-hidden rounded-xl bg-[#14213d] dark:bg-slate-900">
          <div className="flex items-center justify-between gap-2 border-b border-white/10 px-3 py-1.5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-300">
              Preview · what you will copy
            </p>
          </div>
          <pre
            key={audience}
            tabIndex={0}
            aria-label="Preview of the text you will copy"
            className="swap-in max-h-56 overflow-auto whitespace-pre-wrap px-3 py-2.5 font-sans text-xs leading-relaxed text-slate-100"
          >
            {selectedCount === 0 ? "Tick at least one question below to build the message." : previewText}
          </pre>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleCopy}
            disabled={selectedCount === 0}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#0e7c7b] px-3.5 text-xs font-semibold text-white hover:bg-[#0a5f5e] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5" aria-hidden="true" /> Copied
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" aria-hidden="true" /> {sendLabel} ({selectedCount})
              </>
            )}
          </button>
          {isClient && selectedCount > 0 && (
            <>
              <a
                href={`https://wa.me/?text=${encodeURIComponent(previewText)}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                <MessageCircle className="h-3.5 w-3.5" aria-hidden="true" /> WhatsApp
              </a>
              <EmailMenu subject={subject} body={previewText} />
            </>
          )}
          {!isClient && (
            <p className="text-xs text-slate-600">Team notes stay with you. They are never shown to the client.</p>
          )}
        </div>

        {/* Client-only: a link makes no sense for team notes, so it does not appear there */}
        {isClient && analysisId && (
          <div className="swap-in mt-4 border-t border-slate-100 pt-3">
            <SharePanel
              analysisId={analysisId}
              selectedCount={selectedCount}
              onRefresh={onRefresh}
              onNotify={onNotify}
              onOpenReplies={onOpenReplies}
            />
          </div>
        )}
      </section>

      {holdBackCount > 0 && (
        <p role="note" className="px-1 text-xs text-slate-600">
          Crossed-out questions are held back so the client is not overwhelmed. Tick any to add it
          to the message and the link.
        </p>
      )}

      {/* Grouped Question Controls */}
      <div className="space-y-4">
        {PRIORITY_GROUPS.map((grp) => {
          const grpItems = questions.filter((q) => q.priority === grp.key);
          if (grpItems.length === 0) return null;
          return (
            <section
              key={grp.key}
              className="rounded-xl border border-slate-200 bg-white p-4"
            >
              <div className="border-b border-slate-100 pb-2">
                <h3 className="text-sm font-semibold text-slate-900">
                  {grp.title} ({grpItems.length})
                </h3>
                <p className="text-xs text-slate-500">{grp.subtitle}</p>
              </div>
              <ul className="mt-2 divide-y divide-slate-100">
                {grpItems.map((q) => (
                  <li key={q.id} className="group py-3">
                    <div className="flex items-start gap-2.5">
                      <input
                        id={`q-include-${q.id}`}
                        name={`qInclude-${q.id}`}
                        type="checkbox"
                        checked={q.included}
                        onChange={() => toggleInclude(q.id)}
                        aria-label={`Include question: ${q.question}`}
                        className="mt-1 h-4 w-4 rounded border-slate-300"
                      />
                      <div className="min-w-0 flex-1">
                        {editingId === q.id ? (
                          <div className="space-y-2">
                            <textarea
                              id={`q-edit-${q.id}`}
                              name={`qEdit-${q.id}`}
                              rows={2}
                              value={editText}
                              onChange={(e) => setEditText(e.target.value)}
                              className="w-full rounded-md border border-slate-300 p-2 text-sm"
                            />
                            <div className="flex gap-2">
                              <button
                                type="button"
                                onClick={() => saveQuestion(q.id)}
                                className="inline-flex items-center gap-1 rounded bg-slate-900 px-2.5 py-1 text-xs text-white"
                              >
                                <Check className="h-3 w-3" /> Save
                              </button>
                              <button
                                type="button"
                                onClick={() => setEditingId(null)}
                                className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs text-slate-700"
                              >
                                <X className="h-3 w-3" /> Cancel
                              </button>
                            </div>
                          </div>
                        ) : (
                          <>
                            <p
                              className={`text-sm ${
                                q.included ? "text-slate-900" : "text-slate-400 line-through"
                              }`}
                            >
                              {q.question}
                            </p>
                            <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
                              <div className="flex flex-wrap items-center gap-2">
                                <PriorityBadge priority={q.priority} />
                                <span>
                                  {q.area} · {q.dimension.replace(/_/g, " ")}
                                </span>
                                {q.from_baseline && (
                                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-600">
                                    Baseline
                                  </span>
                                )}
                              </div>
                              <select
                                id={`q-status-${q.id}`}
                                name={`qStatus-${q.id}`}
                                aria-label={`Tracking status for question: ${q.question}`}
                                value={q.status || "not_sent"}
                                onChange={(e) =>
                                  void updateQuestionStatus(
                                    q.id,
                                    e.target.value as QuestionStatus
                                  )
                                }
                                className="h-6 rounded border border-slate-200 bg-slate-50 px-2 text-[11px] font-medium text-slate-700"
                              >
                                <option value="not_sent">Not sent</option>
                                <option value="sent">Sent to client</option>
                                <option value="answered">Answered</option>
                              </select>
                            </div>
                          </>
                        )}
                      </div>
                      {editingId !== q.id && (
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(q.id);
                            setEditText(q.question);
                          }}
                          aria-label="Edit question"
                          className="rounded p-1.5 text-slate-400 opacity-50 transition-opacity hover:bg-slate-100 hover:text-slate-700 group-hover:opacity-100 group-focus-within:opacity-100"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
    </div>
  );
};