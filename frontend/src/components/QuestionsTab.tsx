import React, { useState } from "react";
import { Check, Copy, Pencil, X } from "lucide-react";
import type { PriorityLevel, QuestionItem, QuestionStatus } from "../types";
import { formatQuestionsForCopy } from "../utils/formatters";
import { PriorityBadge } from "./StatusBadges";

interface QuestionsTabProps {
  questions: QuestionItem[];
  onUpdateQuestions: (next: QuestionItem[]) => Promise<void>;
}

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
}) => {
  const [copyMode, setCopyMode] = useState<"client" | "internal">("client");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState("");
  const [copied, setCopied] = useState(false);

  const previewText = formatQuestionsForCopy(questions, copyMode);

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

  return (
    <div className="space-y-4">
      {questions.length > 5 && (
        <p
          role="note"
          className="rounded-lg border border-[#b3d5d4] bg-[#ddf3f1]/60 px-3 py-2 text-xs text-[#0a5f5e] dark:border-teal-900/60 dark:bg-teal-950/40 dark:text-teal-200"
        >
          Ask-5-first: the {selectedCount} highest-impact questions are pre-selected so the
          client can answer quickly. {holdBackCount} more are ready to tick when you need them.
        </p>
      )}
      {/* Mode + Copy Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5">
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-600">Format:</span>
          <div className="inline-flex h-8 items-center rounded-lg border border-[#e2dfd7] bg-[#e9e7df] p-0.5 dark:border-slate-700 dark:bg-slate-800">
            <button
              type="button"
              onClick={() => setCopyMode("client")}
              className={`h-7 rounded-md px-2.5 text-xs font-medium transition ${
                copyMode === "client"
                  ? "bg-white text-[#14213d] shadow-sm dark:text-slate-100"
                  : "text-slate-600 hover:text-[#14213d] dark:hover:text-slate-100"
              }`}
            >
              Client message
            </button>
            <button
              type="button"
              onClick={() => setCopyMode("internal")}
              className={`h-7 rounded-md px-2.5 text-xs font-medium transition ${
                copyMode === "internal"
                  ? "bg-white text-[#14213d] shadow-sm dark:text-slate-100"
                  : "text-slate-600 hover:text-[#14213d] dark:hover:text-slate-100"
              }`}
            >
              Internal notes
            </button>
          </div>
        </div>

        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#0e7c7b] px-3 text-xs font-medium text-white hover:bg-[#0a5f5e]"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5" /> Copied ({selectedCount})
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" /> Copy Selected ({selectedCount})
            </>
          )}
        </button>
      </div>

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

      {/* Live Preview */}
      <section className="rounded-xl border border-slate-200 bg-[#14213d] p-4 text-slate-100 dark:bg-slate-900">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Live Copy Preview ({copyMode === "client" ? "Client Message" : "Internal Notes"})
          </h3>
        </div>
        <pre className="mt-2 whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-100">
          {previewText}
        </pre>
      </section>
    </div>
  );
};
