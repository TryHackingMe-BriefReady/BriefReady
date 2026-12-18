import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  FileDown,
  FileText,
  Loader2,
  X,
} from "lucide-react";
import {
  downloadDevPlanDocx,
  downloadDevPlanPdf,
  fetchDevPlanAssessment,
} from "../api";
import type { DevFlowGraph, DevPlanAssessment } from "../types";
import {
  buildDiagramSvgString,
  renderDiagramPngDataUrl,
} from "../utils/diagramExport";

interface DevPlanModalProps {
  analysisId: string;
  category: string;
  graph: DevFlowGraph;
  onClose: () => void;
}

export const DevPlanModal: React.FC<DevPlanModalProps> = ({
  analysisId,
  category,
  graph,
  onClose,
}) => {
  const [assessment, setAssessment] = useState<DevPlanAssessment | null>(null);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState<"pdf" | "docx" | null>(null);
  const [acknowledgedUncertainty, setAcknowledgedUncertainty] = useState(false);
  const [includeDiagram, setIncludeDiagram] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    const prevFocused = document.activeElement as HTMLElement | null;
    closeButtonRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      prevFocused?.focus();
    };
  }, [onClose]);

  const diagramSvgDataUrl = useMemo(() => {
    const svg = buildDiagramSvgString(graph);
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  }, [graph]);

  useEffect(() => {
    setLoading(true);
    setError(null);
    fetchDevPlanAssessment(analysisId)
      .then((data) => {
        setAssessment(data);
        setAcknowledgedUncertainty(!data.is_uncertain);
      })
      .catch((err) => {
        setError(
          err instanceof Error ? err.message : "Failed to prepare development plan."
        );
      })
      .finally(() => setLoading(false));
  }, [analysisId]);

  const handleDownload = async (format: "pdf" | "docx") => {
    if (!assessment) return;
    if (assessment.is_uncertain && !acknowledgedUncertainty) return;
    setDownloading(format);
    setError(null);
    const confirmFlag = assessment.is_uncertain ? acknowledgedUncertainty : true;
    try {
      const pngBase64 = includeDiagram
        ? await renderDiagramPngDataUrl(graph)
        : null;
      const opts = {
        confirmUncertain: confirmFlag,
        includeDiagram,
        diagramPngBase64: pngBase64,
      };
      const blob =
        format === "pdf"
          ? await downloadDevPlanPdf(analysisId, opts)
          : await downloadDevPlanDocx(analysisId, opts);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `briefready-${category}-dev-plan.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : `Failed to generate ${format.toUpperCase()} document.`
      );
    } finally {
      setDownloading(null);
    }
  };

  const blocked =
    loading ||
    downloading !== null ||
    !assessment ||
    (assessment.is_uncertain && !acknowledgedUncertainty);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="dev-plan-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
    >
      <div className="flex max-h-[90vh] w-full max-w-3xl flex-col rounded-2xl bg-white shadow-2xl dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-700">
          <div>
            <h2
              id="dev-plan-modal-title"
              className="text-base font-bold text-slate-900 dark:text-slate-100"
            >
              Project Development Document (Word & PDF)
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Built strictly from extracted requirements, developer resolutions, and your Dev Diagram.
            </p>
          </div>
          <button
            ref={closeButtonRef}
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
          {loading && (
            <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-600">
              <Loader2 className="h-5 w-5 animate-spin" /> Assessing requirements certainty...
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-xs text-rose-900 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200">
              {error}
            </div>
          )}

          {assessment && (
            <>
              {assessment.is_uncertain ? (
                <div className="rounded-xl border-2 border-amber-300 bg-amber-50 p-4 text-amber-950 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-100">
                  <div className="flex items-start gap-2.5">
                    <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600 dark:text-amber-400" />
                    <div className="flex-1">
                      <h3 className="text-sm font-bold">{assessment.warning_title}</h3>
                      <p className="mt-1 text-xs">
                        The client request currently leaves key details unresolved. Unsettled sections in the exported document will stay marked{" "}
                        <strong>To be confirmed</strong> (never guessed).
                      </p>
                      <ul className="mt-2 list-disc space-y-0.5 pl-4 text-xs">
                        {assessment.reasons.map((r, i) => (
                          <li key={i}>{r}</li>
                        ))}
                      </ul>
                      <label className="mt-3 flex items-center gap-2 rounded-lg border border-amber-300 bg-white px-3 py-2 text-xs font-semibold text-slate-900 dark:border-amber-700 dark:bg-slate-900 dark:text-slate-100">
                        <input
                          id="dev-plan-ack-uncertainty"
                          name="devPlanAckUncertainty"
                          type="checkbox"
                          checked={acknowledgedUncertainty}
                          onChange={(e) => setAcknowledgedUncertainty(e.target.checked)}
                          className="h-4 w-4 rounded border-slate-300"
                        />
                        I understand these uncertainties and want to generate the draft document anyway.
                      </label>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  <span>{assessment.warning_title}</span>
                </div>
              )}

              <div className="space-y-2.5">
                {assessment.sections.map((sec) => {
                  const isDiagramSection = sec.title.startsWith("7.");
                  return (
                    <div
                      key={sec.title}
                      className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 dark:border-slate-700 dark:bg-slate-800/50"
                    >
                      <h4 className="text-xs font-bold text-slate-900 dark:text-slate-100">{sec.title}</h4>
                      <p className="mt-1 whitespace-pre-wrap text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                        {sec.body}
                      </p>

                      {isDiagramSection && (
                        <div className="mt-3 rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-700 dark:bg-slate-900">
                          <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold text-slate-900">
                            <input
                              id="dev-plan-include-diagram"
                              name="devPlanIncludeDiagram"
                              type="checkbox"
                              checked={includeDiagram}
                              onChange={(e) => setIncludeDiagram(e.target.checked)}
                              className="h-4 w-4 rounded border-slate-300"
                            />
                            <span>
                              Include Development Diagram image here in the exported PDF / Word document
                            </span>
                          </label>

                          {includeDiagram ? (
                            <div className="mt-2.5 overflow-hidden rounded-lg border border-slate-200 bg-slate-50 p-2 dark:border-slate-700 dark:bg-slate-950">
                              <img
                                src={diagramSvgDataUrl}
                                alt="Development sequence diagram preview"
                                className="max-h-56 w-full object-contain"
                              />
                            </div>
                          ) : (
                            <p className="mt-1.5 text-[11px] italic text-slate-500">
                              Diagram image will not be added to the exported document.
                            </p>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2 border-t border-slate-200 px-5 py-3 dark:border-slate-700">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-100 dark:hover:bg-slate-700"
          >
            Cancel
          </button>

          <button
            type="button"
            disabled={blocked}
            onClick={() => void handleDownload("docx")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-100 dark:hover:bg-slate-700"
          >
            {downloading === "docx" ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" /> Building .docx...
              </>
            ) : (
              <>
                <FileText className="h-4 w-4" /> Download Word (.docx)
              </>
            )}
          </button>

          <button
            type="button"
            disabled={blocked}
            onClick={() => void handleDownload("pdf")}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#0e7c7b] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0a5f5e] disabled:opacity-50"
          >
            {downloading === "pdf" ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" /> Building .pdf...
              </>
            ) : (
              <>
                <FileDown className="h-4 w-4" /> Download PDF (.pdf)
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};