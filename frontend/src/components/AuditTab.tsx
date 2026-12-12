import React, { useState } from "react";
import {
  AlertTriangle,
  Check,
  ChevronDown,
  ChevronRight,
  Info,
  LayoutGrid,
  Pencil,
  Quote as QuoteIcon,
  Trash2,
  X,
} from "lucide-react";
import type {
  AreaCoverage,
  DependencyHint,
  Finding,
  FindingPatchPayload,
  FindingStatus,
  PriorityLevel,
  RecommendedItem,
} from "../types";
import {
  EvidenceBadge,
  PriorityBadge,
  ResolutionBadge,
  StatusBadge,
  evidenceFlagLabel,
} from "./StatusBadges";

interface AuditTabProps {
  findings: Finding[];
  coverage: AreaCoverage[];
  recommended: RecommendedItem[];
  dependencyHints: DependencyHint[];
  activeFindingId: string | null;
  onJumpToQuote: (findingId: string) => void;
  onPatchFinding: (patch: FindingPatchPayload) => Promise<void>;
  onToggleRecommendedQuestion: (kbId: string) => Promise<void>;
  onDismissRecommended: (kbId: string) => Promise<void>;
}

const PRIORITY_ORDER: Record<PriorityLevel, number> = {
  critical: 0,
  important: 1,
  optional: 2,
};

const LEFT_ACCENT: Record<FindingStatus, string> = {
  conflicting: "border-l-4 border-l-rose-500",
  unclear: "border-l-4 border-l-amber-500",
  missing: "border-l-4 border-l-slate-400",
  confirmed: "border-l-4 border-l-emerald-500",
};

export const AuditTab: React.FC<AuditTabProps> = ({
  findings,
  coverage,
  recommended,
  dependencyHints,
  activeFindingId,
  onJumpToQuote,
  onPatchFinding,
  onToggleRecommendedQuestion,
  onDismissRecommended,
}) => {
  const [statusFilter, setStatusFilter] = useState<FindingStatus | "all">("all");
  const [areaFilter, setAreaFilter] = useState<string>("all");
  const [dimensionFilter, setDimensionFilter] = useState<string>("all");
  const [showCoverageMap, setShowCoverageMap] = useState(false);
  const [showConfirmedGroup, setShowConfirmedGroup] = useState(true);
  const [showResolvedGroup, setShowResolvedGroup] = useState(false);
  const [showRecommended, setShowRecommended] = useState(false);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editStmt, setEditStmt] = useState("");
  const [editNote, setEditNote] = useState("");
  const [editPriority, setEditPriority] = useState<PriorityLevel>("important");

  const [resolvingId, setResolvingId] = useState<string | null>(null);
  const [resolveAnswer, setResolveAnswer] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [triageIndex, setTriageIndex] = useState(0);

  const areas = Array.from(new Set(coverage.map((c) => c.area)));

  const matchesFilter = (f: Finding) => {
    if (statusFilter !== "all" && f.status !== statusFilter) return false;
    if (areaFilter !== "all" && f.area !== areaFilter) return false;
    if (dimensionFilter !== "all" && f.dimension !== dimensionFilter) return false;
    return true;
  };

  const sortByPriority = (list: Finding[]) =>
    [...list].sort(
      (a, b) =>
        PRIORITY_ORDER[a.priority || "optional"] -
        PRIORITY_ORDER[b.priority || "optional"]
    );

  const filtered = findings.filter(matchesFilter);

  const openConflicts = filtered.filter(
    (f) => f.status === "conflicting" && f.resolution.state === "open"
  );
  const openNeedsClarification = sortByPriority(
    filtered.filter(
      (f) =>
        (f.status === "unclear" || f.status === "missing") &&
        f.resolution.state === "open"
    )
  );
  const openTriageQueue = [...openConflicts, ...openNeedsClarification];
  const stepTriage = (delta: number) => {
    if (openTriageQueue.length === 0) return;
    const nextIdx =
      (triageIndex + delta + openTriageQueue.length) % openTriageQueue.length;
    setTriageIndex(nextIdx);
    const target = openTriageQueue[nextIdx];
    const card = document.getElementById(`finding-card-${target.id}`);
    card?.scrollIntoView({ behavior: "smooth", block: "center" });
    if (target.quotes.length > 0) {
      onJumpToQuote(target.id);
    }
  };
  const confirmedList = filtered.filter(
    (f) => f.status === "confirmed" && f.resolution.state === "open"
  );
  const resolvedOrDeferred = filtered.filter(
    (f) => f.resolution.state !== "open"
  );

  const startEdit = (f: Finding) => {
    setEditingId(f.id);
    setEditStmt(f.statement);
    setEditNote(f.note || "");
    setEditPriority(f.priority || "important");
  };

  const saveEdit = async (id: string) => {
    setBusyId(id);
    try {
      await onPatchFinding({
        id,
        statement: editStmt,
        note: editNote,
        priority: editPriority,
      });
      setEditingId(null);
    } catch {
      // Error banner is displayed by parent App
    } finally {
      setBusyId(null);
    }
  };

  const submitResolve = async (id: string) => {
    if (!resolveAnswer.trim()) return;
    setBusyId(id);
    try {
      await onPatchFinding({
        id,
        resolution: { state: "resolved", answer: resolveAnswer.trim() },
      });
      setResolvingId(null);
      setResolveAnswer("");
    } catch {
      // Error banner is displayed by parent App
    } finally {
      setBusyId(null);
    }
  };

  const handleDefer = async (id: string) => {
    setBusyId(id);
    try {
      await onPatchFinding({
        id,
        resolution: {
          state: "deferred",
          answer: "Deferred to later phase / out of scope",
        },
      });
    } catch {
      // Error banner is displayed by parent App
    } finally {
      setBusyId(null);
    }
  };

  const handleReopen = async (id: string) => {
    setBusyId(id);
    try {
      await onPatchFinding({
        id,
        resolution: { state: "open", answer: null },
      });
    } catch {
      // Error banner is displayed by parent App
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (id: string) => {
    setBusyId(id);
    try {
      await onPatchFinding({ id, delete: true });
    } finally {
      setBusyId(null);
    }
  };

  const renderFindingCard = (f: Finding) => {
    const isHighlighted = f.id === activeFindingId;
    const isEditing = editingId === f.id;
    const isResolving = resolvingId === f.id;
    const isBusy = busyId === f.id;

    return (
      <article
        key={f.id}
        id={`finding-card-${f.id}`}
        className={`rounded-xl border bg-white p-3.5 transition ${LEFT_ACCENT[f.status]} ${
          isHighlighted
            ? "border-blue-500 ring-2 ring-blue-200"
            : "border-slate-200"
        }`}
      >
        <div className="flex items-start justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <StatusBadge status={f.status} />
            {f.status !== "confirmed" && <PriorityBadge priority={f.priority} />}
            <ResolutionBadge state={f.resolution.state} />
            <EvidenceBadge flags={f.evidence_flags} />
            <span className="text-xs font-medium text-slate-500">
              {f.area} · {f.dimension.replace(/_/g, " ")}
            </span>
          </div>

          <div className="flex shrink-0 items-center gap-1">
            <button
              type="button"
              onClick={() => startEdit(f)}
              aria-label={`Edit finding ${f.statement}`}
              className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              title="Edit"
            >
              <Pencil className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              disabled={isBusy}
              onClick={() => handleDelete(f.id)}
              aria-label={`Delete finding ${f.statement}`}
              className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-700"
              title="Remove"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {isEditing ? (
          <div className="mt-3 space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
            <label className="block text-xs font-medium text-slate-700">
              Statement
              <input
                id={`edit-stmt-${f.id}`}
                name={`editStmt-${f.id}`}
                type="text"
                value={editStmt}
                onChange={(e) => setEditStmt(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium text-slate-700">
              What is undefined / note
              <input
                id={`edit-note-${f.id}`}
                name={`editNote-${f.id}`}
                type="text"
                value={editNote}
                onChange={(e) => setEditNote(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium text-slate-700">
              Priority
              <select
                id={`edit-prio-${f.id}`}
                name={`editPrio-${f.id}`}
                value={editPriority}
                onChange={(e) => setEditPriority(e.target.value as PriorityLevel)}
                className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
              >
                <option value="critical">Critical</option>
                <option value="important">Important</option>
                <option value="optional">Optional</option>
              </select>
            </label>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={isBusy}
                onClick={() => saveEdit(f.id)}
                className="inline-flex items-center gap-1 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
              >
                <Check className="h-3.5 w-3.5" /> Save
              </button>
              <button
                type="button"
                onClick={() => setEditingId(null)}
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
              >
                <X className="h-3.5 w-3.5" /> Cancel
              </button>
            </div>
          </div>
        ) : (
          <div className="mt-2">
            <p className="text-sm font-medium text-slate-900">{f.statement}</p>
            {f.note && (
              <p className="mt-1 text-xs text-slate-600">{f.note}</p>
            )}
          </div>
                  )}

        {f.evidence_flags && f.evidence_flags.length > 0 && (
          <p className="mt-1.5 text-xs text-amber-800" role="note">
            Check wording: {f.evidence_flags.map(evidenceFlagLabel).join("; ")}. Edit
            the statement so it says no more than the client wrote.
          </p>
        )}

        {f.quotes.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {f.quotes.map((q, idx) => (
              <button
                key={`${f.id}-q-${idx}`}
                type="button"
                onClick={() => onJumpToQuote(f.id)}
                className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-left text-xs text-slate-700 hover:border-blue-300 hover:bg-blue-50"
                title="Locate quote in original request"
              >
                <QuoteIcon className="h-3 w-3 shrink-0 text-slate-400" />
                <span className="italic">“{q.text}”</span>
              </button>
            ))}
          </div>
        )}

        {f.evidence_flags && f.evidence_flags.length > 0 && (
          <p className="mt-1.5 text-xs text-amber-800 dark:text-amber-300" role="note">
            Check wording: {f.evidence_flags.map(evidenceFlagLabel).join("; ")}. Edit
            the statement so it says no more than the client wrote.
          </p>
        )}

        {f.resolution.state === "resolved" && f.resolution.answer && (
          <div className="mt-2 rounded-lg border border-sky-200 bg-sky-50 px-3 py-1.5 text-xs text-sky-950">
            <span className="font-semibold">Client Answer: </span>
            <span>{f.resolution.answer}</span>
          </div>
        )}

        {isResolving && (
          <div className="mt-2.5 space-y-2 rounded-lg border border-sky-200 bg-sky-50/70 p-3">
            <label className="block text-xs font-semibold text-sky-950">
              Confirmed answer from client:
              <input
                id={`resolve-answer-${f.id}`}
                name={`resolveAnswer-${f.id}`}
                type="text"
                placeholder="e.g., Target launch is Nov 15; budget $5,000"
                value={resolveAnswer}
                onChange={(e) => setResolveAnswer(e.target.value)}
                className="mt-1 w-full rounded-md border border-sky-300 bg-white px-2.5 py-1.5 text-sm text-slate-900"
              />
            </label>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={isBusy || !resolveAnswer.trim()}
                onClick={() => submitResolve(f.id)}
                className="rounded-md bg-sky-700 px-3 py-1 text-xs font-medium text-white hover:bg-sky-800 disabled:opacity-50"
              >
                Confirm & Update Brief
              </button>
              <button
                type="button"
                onClick={() => {
                  setResolvingId(null);
                  setResolveAnswer("");
                }}
                className="rounded-md border border-slate-300 bg-white px-3 py-1 text-xs font-medium text-slate-700"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {f.status !== "confirmed" && !isResolving && (
          <div className="mt-2.5 flex flex-wrap gap-2">
            {f.resolution.state === "open" ? (
              <>
                <button
                  type="button"
                  onClick={() => {
                    setResolvingId(f.id);
                    setResolveAnswer("");
                  }}
                  className="rounded-md border border-sky-300 bg-sky-50 px-2.5 py-1 text-xs font-medium text-sky-900 hover:bg-sky-100"
                >
                  Resolve
                </button>
                <button
                  type="button"
                  disabled={isBusy}
                  onClick={() => handleDefer(f.id)}
                  className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100"
                >
                  Defer
                </button>
              </>
            ) : (
              <button
                type="button"
                disabled={isBusy}
                onClick={() => handleReopen(f.id)}
                className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100"
              >
                Reopen
              </button>
            )}
          </div>
        )}
      </article>
    );
  };

  const visibleRecommended = recommended.filter((r) => !r.dismissed);

  return (
    <div className="space-y-4">
      {/* Compact Filter Bar + Coverage Map Toggle */}
      <div className="rounded-xl border border-slate-200 bg-white p-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter findings">
            {(["all", "conflicting", "unclear", "missing", "confirmed"] as const).map(
              (st) => {
                const count =
                  st === "all"
                    ? findings.length
                    : findings.filter((f) => f.status === st).length;
                return (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setStatusFilter(st)}
                    className={`rounded-full border px-2.5 py-1 text-xs font-medium capitalize transition ${
                      statusFilter === st
                        ? "border-slate-900 bg-slate-900 text-white"
                        : "border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    {st} ({count})
                  </button>
                );
              }
            )}
          </div>

          <div className="flex items-center gap-2">
            <select
              id="audit-area-filter"
              name="auditAreaFilter"
              aria-label="Filter by area"
              value={areaFilter}
              onChange={(e) => {
                setAreaFilter(e.target.value);
                setDimensionFilter("all");
              }}
              className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs text-slate-700"
            >
              <option value="all">All areas</option>
              {areas.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => setShowCoverageMap(!showCoverageMap)}
              className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                showCoverageMap || dimensionFilter !== "all"
                  ? "border-blue-300 bg-blue-50 text-blue-800"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              <LayoutGrid className="h-3.5 w-3.5" />
              Coverage Map
            </button>
          </div>
        </div>

        {(areaFilter !== "all" || dimensionFilter !== "all" || statusFilter !== "all") && (
          <div className="mt-2 flex items-center justify-between border-t border-slate-100 pt-2 text-xs text-slate-600">
            <span>
              Showing {filtered.length} of {findings.length} items
              {dimensionFilter !== "all" ? ` · ${dimensionFilter.replace(/_/g, " ")}` : ""}
            </span>
            <button
              type="button"
              onClick={() => {
                setAreaFilter("all");
                setDimensionFilter("all");
                setStatusFilter("all");
              }}
              className="font-medium text-blue-600 hover:underline"
            >
              Clear filters
            </button>
          </div>
        )}

        {openTriageQueue.length > 0 && (
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2 text-xs">
            <span className="font-medium text-slate-600">
              Guided triage:{" "}
              <strong className="text-slate-900">
                {Math.min(triageIndex + 1, openTriageQueue.length)} of{" "}
                {openTriageQueue.length}
              </strong>{" "}
              open item{openTriageQueue.length === 1 ? "" : "s"}
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => stepTriage(-1)}
                className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
              >
                Prev Open
              </button>
              <button
                type="button"
                onClick={() => stepTriage(1)}
                className="rounded-md bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-slate-800"
              >
                Next Open Issue →
              </button>
            </div>
          </div>
        )}

        {showCoverageMap && (
          <div className="mt-3 grid gap-2.5 border-t border-slate-100 pt-3 sm:grid-cols-2">
            {coverage.map((grp) => (
              <div key={grp.area} className="rounded-lg bg-slate-50 p-2">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-600">
                  {grp.area}
                </p>
                <div className="mt-1.5 flex flex-wrap gap-1">
                  {grp.dimensions.map((d) => {
                    const chipColor =
                      d.dominant_status === "conflicting"
                        ? "bg-rose-100 text-rose-900 border-rose-300"
                        : d.dominant_status === "unclear"
                        ? "bg-amber-100 text-amber-900 border-amber-300"
                        : d.dominant_status === "confirmed" || d.dominant_status === "resolved"
                        ? "bg-emerald-100 text-emerald-900 border-emerald-300"
                        : d.dominant_status === "missing"
                        ? "bg-slate-200 text-slate-800 border-slate-300"
                        : "bg-white text-slate-400 border-slate-200";
                    return (
                      <button
                        key={d.dimension}
                        type="button"
                        onClick={() =>
                          setDimensionFilter(
                            dimensionFilter === d.dimension ? "all" : d.dimension
                          )
                        }
                        className={`rounded border px-1.5 py-0.5 text-[11px] font-medium ${chipColor} ${
                          dimensionFilter === d.dimension ? "ring-2 ring-blue-600" : ""
                        }`}
                      >
                        {d.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 1. Conflict Spotlight (pinned if present) */}
      {openConflicts.length > 0 && (
        <section
          aria-label="Conflicts to clarify"
          className="rounded-xl border border-rose-300 bg-rose-50/70 p-4"
        >
          <div className="flex items-center gap-2 text-rose-900">
            <AlertTriangle className="h-4 w-4 shrink-0 text-rose-600" />
            <h3 className="text-sm font-bold">
              Contradictions Detected ({openConflicts.length}) — Resolve First
            </h3>
          </div>
          <div className="mt-3 space-y-3">
            {openConflicts.map((c) => renderFindingCard(c))}
          </div>
        </section>
      )}

      {/* 2. Open Unclear & Missing Items (prioritised) */}
      {openNeedsClarification.length > 0 && (
        <section aria-label="Needs client clarification" className="space-y-2.5">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">
            Needs Clarification ({openNeedsClarification.length})
          </h3>
          <div className="space-y-2.5">
            {openNeedsClarification.map((f) => renderFindingCard(f))}
          </div>
        </section>
      )}

      {/* 3. Confirmed from Request */}
      {confirmedList.length > 0 && (
        <section aria-label="Confirmed requirements" className="space-y-2.5">
          <button
            type="button"
            onClick={() => setShowConfirmedGroup(!showConfirmedGroup)}
            className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-emerald-800"
          >
            {showConfirmedGroup ? (
              <ChevronDown className="h-4 w-4" />
            ) : (
              <ChevronRight className="h-4 w-4" />
            )}
            Confirmed from Client Request ({confirmedList.length})
          </button>
          {showConfirmedGroup && (
            <div className="space-y-2.5">
              {confirmedList.map((f) => renderFindingCard(f))}
            </div>
          )}
        </section>
      )}

      {/* 4. Resolved / Deferred */}
      {resolvedOrDeferred.length > 0 && (
        <section aria-label="Resolved or deferred items" className="space-y-2.5">
          <button
            type="button"
            onClick={() => setShowResolvedGroup(!showResolvedGroup)}
            className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-sky-800"
          >
            {showResolvedGroup ? (
              <ChevronDown className="h-4 w-4" />
            ) : (
              <ChevronRight className="h-4 w-4" />
            )}
            Resolved / Deferred ({resolvedOrDeferred.length})
          </button>
          {showResolvedGroup && (
            <div className="space-y-2.5">
              {resolvedOrDeferred.map((f) => renderFindingCard(f))}
            </div>
          )}
        </section>
      )}

      {filtered.length === 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-sm text-slate-500">
          No findings match the current filter.
        </div>
      )}

      {/* 5. Separate Recommended Baseline Section (collapsed by default for clarity) */}
      <section
        aria-label="Recommended baseline suggestions"
        className="rounded-xl border-2 border-dashed border-slate-300 bg-slate-50/80 p-3.5"
      >
        <button
          type="button"
          onClick={() => setShowRecommended(!showRecommended)}
          className="flex w-full items-center justify-between text-left"
        >
          <div className="flex items-center gap-2">
            {showRecommended ? (
              <ChevronDown className="h-4 w-4 text-slate-600" />
            ) : (
              <ChevronRight className="h-4 w-4 text-slate-600" />
            )}
            <div>
              <h3 className="text-xs font-semibold text-slate-900">
                Recommended – suggested by category baseline ({visibleRecommended.length})
              </h3>
              <p className="text-[11px] text-slate-600">
                Not mentioned by the client and never counted as confirmed requirements.
              </p>
            </div>
          </div>
          {dependencyHints.length > 0 && (
            <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[11px] font-medium text-indigo-800">
              {dependencyHints.length} dependency hint{dependencyHints.length > 1 ? "s" : ""}
            </span>
          )}
        </button>

        {showRecommended && (
          <div className="mt-3 space-y-2.5">
            {dependencyHints.length > 0 && (
              <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-3">
                <p className="flex items-center gap-1.5 text-xs font-semibold text-indigo-950">
                  <Info className="h-4 w-4 text-indigo-700" />
                  Dependency Hints (Category Baseline)
                </p>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-xs text-indigo-900">
                  {dependencyHints.map((h) => (
                    <li key={h.id}>{h.message}</li>
                  ))}
                </ul>
              </div>
            )}

            {visibleRecommended.map((rec) => (
              <div
                key={rec.id}
                className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-slate-200 bg-white p-3"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                      {rec.source_label}
                    </span>
                    <PriorityBadge priority={rec.priority} />
                  </div>
                  <p className="mt-1 text-sm font-medium text-slate-900">{rec.label}</p>
                  <p className="mt-0.5 text-xs text-slate-600">{rec.question}</p>
                </div>
                <div className="flex items-center gap-2">
                  <label className="inline-flex items-center gap-1.5 text-xs text-slate-700">
                    <input
                      id={`rec-q-${rec.kb_id}`}
                      name={`recQ-${rec.kb_id}`}
                      type="checkbox"
                      checked={rec.included_in_questions}
                      onChange={() => onToggleRecommendedQuestion(rec.kb_id)}
                      className="rounded border-slate-300"
                    />
                    Ask client
                  </label>
                  <button
                    type="button"
                    onClick={() => onDismissRecommended(rec.kb_id)}
                    className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                    title="Dismiss"
                    aria-label={`Dismiss ${rec.label}`}
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
