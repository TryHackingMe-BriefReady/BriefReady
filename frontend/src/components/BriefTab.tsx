import React, { useState } from "react";
import { Check, Copy, Download, Eye, Pencil, X } from "lucide-react";
import type { AnalysisResponse, BriefSections } from "../types";
import {
  BRIEF_SECTION_ORDER,
  formatBriefMarkdown,
  formatBriefPlainText,
} from "../utils/formatters";
import { ProvenanceBadge } from "./StatusBadges";

interface BriefTabProps {
  analysis: AnalysisResponse;
  onSaveSection: (key: keyof BriefSections, content: string) => Promise<void>;
}

export const BriefTab: React.FC<BriefTabProps> = ({ analysis, onSaveSection }) => {
  const [editingKey, setEditingKey] = useState<keyof BriefSections | null>(null);
  const [draftContent, setDraftContent] = useState("");
  const [copiedMode, setCopiedMode] = useState<"md" | "txt" | null>(null);
  const [saving, setSaving] = useState(false);
  const [clientPreview, setClientPreview] = useState(false);

  const handleCopy = async (mode: "md" | "txt") => {
    const text =
      mode === "md" ? formatBriefMarkdown(analysis) : formatBriefPlainText(analysis);
    await navigator.clipboard.writeText(text);
    setCopiedMode(mode);
    window.setTimeout(() => setCopiedMode(null), 2000);
  };

  const handleDownloadMd = () => {
    const md = formatBriefMarkdown(analysis);
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `briefready-${analysis.classification.category}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const saveEdit = async (key: keyof BriefSections) => {
    setSaving(true);
    try {
      await onSaveSection(key, draftContent.trim() || "To be confirmed");
      setEditingKey(null);
    } catch {
      // Error banner is displayed by parent App
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5">
        <p className="text-xs text-slate-600">
          Confirmed details only · Unresolved fields stay{" "}
          <span className="font-semibold text-slate-800">To be confirmed</span>
        </p>
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              setClientPreview((v) => !v);
              setEditingKey(null);
            }}
            className={`inline-flex h-8 items-center gap-1.5 rounded-lg border px-2.5 text-xs font-medium transition ${
              clientPreview
                ? "border-[#b3d5d4] bg-[#ddf3f1] text-[#0a5f5e]"
                : "border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
            }`}
          >
            <Eye className="h-3.5 w-3.5" />
            {clientPreview ? "Exit Preview" : "Client Preview"}
          </button>
          <button
            type="button"
            onClick={() => handleCopy("txt")}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            {copiedMode === "txt" ? (
              <>
                <Check className="h-3.5 w-3.5" /> Copied Text
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" /> Plain Text
              </>
            )}
          </button>
          <button
            type="button"
            onClick={handleDownloadMd}
            title="Download Markdown (.md)"
            className="inline-flex h-8 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Download className="h-3.5 w-3.5" /> .md
          </button>
          <button
            type="button"
            onClick={() => handleCopy("md")}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#0e7c7b] px-3 text-xs font-medium text-white hover:bg-[#0a5f5e]"
          >
            {copiedMode === "md" ? (
              <>
                <Check className="h-3.5 w-3.5" /> Copied
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" /> Copy Markdown
              </>
            )}
          </button>
        </div>
      </div>

      <div className="space-y-3">
        {BRIEF_SECTION_ORDER.map((key) => {
          const sec = analysis.brief[key];
          const isEditing = editingKey === key;
          const isTbc = sec.content.trim() === "To be confirmed";

          return (
            <section
              key={key}
              className="group rounded-xl border border-slate-200 bg-white p-4 transition hover:border-slate-300"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-semibold text-slate-900">{sec.title}</h3>
                  <ProvenanceBadge provenance={sec.provenance} />
                </div>
                {!clientPreview && !isEditing && (
                  <button
                    type="button"
                    onClick={() => {
                      setEditingKey(key);
                      setDraftContent(sec.content);
                    }}
                    className="inline-flex h-7 items-center gap-1 rounded-md px-2 text-xs font-medium text-slate-500 opacity-70 transition-opacity hover:bg-slate-100 hover:text-slate-900 group-hover:opacity-100 group-focus-within:opacity-100"
                  >
                    <Pencil className="h-3 w-3" /> Edit
                  </button>
                )}
              </div>

              {!clientPreview && isEditing ? (
                <div className="mt-2.5 space-y-2">
                  <textarea
                    id={`brief-section-${key}`}
                    name={`briefSection-${key}`}
                    rows={4}
                    value={draftContent}
                    onChange={(e) => setDraftContent(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 p-2.5 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => saveEdit(key)}
                      className="inline-flex items-center gap-1 rounded-md bg-[#0e7c7b] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#0a5f5e]"
                    >
                      <Check className="h-3.5 w-3.5" /> Save Section
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingKey(null)}
                      className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
                    >
                      <X className="h-3.5 w-3.5" /> Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <div
                  onClick={() => {
                    if (clientPreview) return;
                    setEditingKey(key);
                    setDraftContent(sec.content);
                  }}
                  role={clientPreview ? undefined : "button"}
                  tabIndex={clientPreview ? undefined : 0}
                  onKeyDown={(e) => {
                    if (!clientPreview && e.key === "Enter") {
                      setEditingKey(key);
                      setDraftContent(sec.content);
                    }
                  }}
                  className={`mt-2 whitespace-pre-wrap rounded-lg p-1.5 text-sm transition ${
                    clientPreview ? "" : "cursor-pointer hover:bg-slate-50"
                  } ${isTbc ? "italic text-slate-400" : "text-slate-800"}`}
                >
                  {sec.content}
                </div>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
};
