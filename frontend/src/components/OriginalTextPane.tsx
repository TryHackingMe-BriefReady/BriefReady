import React, { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  Pencil,
  Play,
  Quote as QuoteIcon,
  X,
} from "lucide-react";
import type { Finding, FindingStatus, VerificationWarning } from "../types";
import { buildTextSegments } from "../utils/highlights";

interface OriginalTextPaneProps {
  originalText: string;
  findings: Finding[];
  warnings: VerificationWarning[];
  quotesVerifiedCount: number;
  quotesTotalCount: number;
  activeFindingId: string | null;
  flashFindingId: string | null;
  rerunning: boolean;
  maxChars?: number;
  onSelectFinding: (findingId: string) => void;
  onRerunWithText: (updatedText: string) => Promise<void>;
}

const SEGMENT_CLASSES: Record<FindingStatus, string> = {
  confirmed:
    "bg-emerald-100/90 text-emerald-950 border-b-2 border-emerald-600 hover:bg-emerald-200/80",
  unclear:
    "bg-amber-100/85 text-amber-950 border-b-2 border-dashed border-amber-600 hover:bg-amber-200/80",
  conflicting:
    "bg-rose-100/90 text-rose-950 underline decoration-wavy decoration-rose-600 underline-offset-4 hover:bg-rose-200/80",
  missing: "",
};

export const OriginalTextPane: React.FC<OriginalTextPaneProps> = ({
  originalText,
  findings,
  warnings,
  quotesVerifiedCount,
  quotesTotalCount,
  activeFindingId,
  flashFindingId,
  rerunning,
  maxChars = 5000,
  onSelectFinding,
  onRerunWithText,
}) => {
  const [isEditingInput, setIsEditingInput] = useState(false);
  const [draftText, setDraftText] = useState(originalText);

  useEffect(() => {
    setDraftText(originalText);
    setIsEditingInput(false);
  }, [originalText]);

  const segments = useMemo(
    () => buildTextSegments(originalText, findings),
    [originalText, findings]
  );

  const reviewedPct = useMemo(() => {
    let totalNonWs = 0;
    let coveredNonWs = 0;
    for (const seg of segments) {
      const nonWs = seg.text.replace(/\s+/g, "").length;
      totalNonWs += nonWs;
      if (seg.dominantStatus !== null) coveredNonWs += nonWs;
    }
    if (totalNonWs === 0) return 0;
    return Math.round((coveredNonWs / totalNonWs) * 100);
  }, [segments]);

  const handleRerunSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draftText.trim() || draftText.length > maxChars) return;
    await onRerunWithText(draftText);
    setIsEditingInput(false);
  };

  return (
    <aside
      aria-label="Original client request with verified quote highlights"
      className="rounded-xl border border-slate-200 bg-white shadow-sm lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)] lg:flex lg:flex-col"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <QuoteIcon className="h-4 w-4 text-slate-600" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-slate-900">
            Original Request
          </h2>
        </div>

        <div className="flex items-center gap-2">
          <span
            className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-800"
            title="Quotes checked as exact substrings of the stored original text"
          >
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            {quotesVerifiedCount}/{quotesTotalCount} verified
          </span>

          {!isEditingInput && (
            <button
              type="button"
              disabled={rerunning}
              onClick={() => {
                setDraftText(originalText);
                setIsEditingInput(true);
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
            >
              <Pencil className="h-3 w-3" />
              Edit & Re-run
            </button>
          )}
        </div>
      </div>

      {isEditingInput ? (
        <form onSubmit={handleRerunSubmit} className="flex flex-col gap-3 p-4">
          <p className="text-xs text-slate-600">
            Update the client request below and re-run the analysis without leaving this report.
          </p>
          <textarea
            id="original-text-edit"
            name="originalTextEdit"
            aria-label="Edit client request and re-run"
            rows={12}
            value={draftText}
            onChange={(e) => setDraftText(e.target.value)}
            className="w-full rounded-xl border border-slate-300 p-3 text-sm leading-relaxed text-slate-900 focus:border-slate-900 focus:outline-none"
          />
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Changes only take effect when you click Re-run.</span>
            <span className={draftText.length > maxChars ? "font-semibold text-rose-600" : ""}>
              {draftText.length} / {maxChars}
            </span>
          </div>
          <div className="flex flex-wrap items-center justify-end gap-2">
            <button
              type="button"
              disabled={rerunning}
              onClick={() => {
                setDraftText(originalText);
                setIsEditingInput(false);
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <X className="h-3.5 w-3.5" /> Cancel
            </button>
            <button
              type="submit"
              disabled={rerunning || !draftText.trim() || draftText.length > maxChars}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {rerunning ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" /> Re-running...
                </>
              ) : (
                <>
                  <Play className="h-3.5 w-3.5" /> Re-run Analysis
                </>
              )}
            </button>
          </div>
        </form>
      ) : (
        <>
          {/* Legend (uses text + line style + color, never color alone) */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 bg-slate-50 px-4 py-2 text-xs text-slate-700">
            <div className="flex flex-wrap items-center gap-3">
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block rounded border-b-2 border-emerald-600 bg-emerald-100 px-1.5 py-0.5 font-medium text-emerald-950">
                  Abc
                </span>
                <span>Confirmed</span>
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block rounded border-b-2 border-dashed border-amber-600 bg-amber-100 px-1.5 py-0.5 font-medium text-amber-950">
                  Abc
                </span>
                <span>Unclear</span>
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block rounded bg-rose-100 px-1.5 py-0.5 font-medium text-rose-950 underline decoration-rose-600 decoration-wavy">
                  Abc
                </span>
                <span>Conflicting</span>
              </span>
            </div>
            <span
              className="text-[11px] font-medium text-slate-500"
              title="Share of non-whitespace input text mapped to Confirmed, Unclear, or Conflicting findings"
            >
              {reviewedPct}% highlighted
            </span>
          </div>

          {warnings.length > 0 && (
            <div
              role="alert"
              className="border-b border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900"
            >
              <div className="flex items-start gap-2">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                <div>
                  <p className="font-semibold">
                    {warnings.length} quote verification notice
                    {warnings.length === 1 ? "" : "s"}
                  </p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4">
                    {warnings.map((w, idx) => (
                      <li key={`${w.finding_id}-${idx}`}>{w.message}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          <div className="overflow-y-auto px-4 py-4 text-sm leading-7 text-slate-800 whitespace-pre-wrap break-words">
            {segments.map((seg) => {
              if (!seg.dominantStatus || seg.spans.length === 0) {
                return <span key={`${seg.start}-${seg.end}`}>{seg.text}</span>;
              }

              const primaryFindingId = seg.spans[0].findingId;
              const isActive = seg.spans.some((s) => s.findingId === activeFindingId);
              const isFlashing = seg.spans.some((s) => s.findingId === flashFindingId);
              const overlapLabel = seg.spans
                .map((s) => `[${s.status.toUpperCase()}] ${s.statement}`)
                .join(" | ");

              return (
                <button
                  key={`${seg.start}-${seg.end}`}
                  type="button"
                  data-finding-ids={seg.spans.map((s) => s.findingId).join(",")}
                  id={`quote-seg-${seg.start}-${seg.end}`}
                  onClick={() => onSelectFinding(primaryFindingId)}
                  title={`${overlapLabel}${seg.spans.length > 1 ? " (Overlapping quotes)" : ""}`}
                  className={`inline cursor-pointer rounded-sm px-0.5 text-left transition ${
                    SEGMENT_CLASSES[seg.dominantStatus]
                  } ${isActive ? "ring-2 ring-blue-600 ring-offset-1" : ""} ${
                    isFlashing ? "quote-flash" : ""
                  }`}
                >
                  {seg.text}
                  {seg.spans.length > 1 && (
                    <sup className="ml-0.5 text-[10px] font-bold text-slate-950">
                      +{seg.spans.length - 1}
                    </sup>
                  )}
                </button>
              );
            })}
          </div>
        </>
      )}
    </aside>
  );
};
