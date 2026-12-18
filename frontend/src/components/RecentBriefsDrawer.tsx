import React, { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  Clock,
  FolderOpen,
  Loader2,
  Search,
  Trash2,
  X,
  FileClock,
} from "lucide-react";
import { deleteAnalysis, listAnalyses } from "../api";
import { EmptyState } from "./EmptyState";
import type { AnalysisListItem } from "../types";

interface RecentBriefsDrawerProps {
  open: boolean;
  activeAnalysisId: string | null;
  onClose: () => void;
  onSelectAnalysis: (id: string) => Promise<void>;
  onDeletedActive: (id: string) => void;
  onNotify: (msg: string) => void;
}

export const RecentBriefsDrawer: React.FC<RecentBriefsDrawerProps> = ({
  open,
  activeAnalysisId,
  onClose,
  onSelectAnalysis,
  onDeletedActive,
  onNotify,
}) => {
  const [items, setItems] = useState<AnalysisListItem[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [openingId, setOpeningId] = useState<string | null>(null);
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);

  const fetchList = async (searchText: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await listAnalyses(30, searchText);
      setItems(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load saved analyses."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!open) return;
    const prevFocused = document.activeElement as HTMLElement | null;
    closeBtnRef.current?.focus();
    void fetchList("");
    setConfirmDeleteId(null);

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
  }, [open, onClose]);

  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => {
      void fetchList(query);
    }, 220);
    return () => window.clearTimeout(timer);
  }, [query, open]);

  if (!open) return null;

  const handleOpen = async (id: string) => {
    setOpeningId(id);
    try {
      await onSelectAnalysis(id);
      onClose();
    } finally {
      setOpeningId(null);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteAnalysis(id);
      setItems((prev) => prev.filter((item) => item.id !== id));
      setConfirmDeleteId(null);
      if (activeAnalysisId === id) {
        onDeletedActive(id);
      }
      onNotify("Saved brief permanently deleted.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete analysis.");
    }
  };

  const signalStyle = (signal: AnalysisListItem["ready_signal"]) => {
    if (signal === "no_critical_blockers") {
      return "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800";
    }
    if (signal === "review_warnings") {
      return "bg-amber-50 text-amber-900 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800";
    }
    return "bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800";
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="recent-briefs-title"
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/50"
    >
      <div className="flex h-full w-full max-w-md flex-col border-l border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div>
            <h2
              id="recent-briefs-title"
              className="text-base font-bold text-slate-900 dark:text-slate-100"
            >
              Recent Briefs
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Reopen or manage saved client request reviews.
            </p>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            aria-label="Close recent briefs drawer"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="border-b border-slate-200 px-5 py-3 dark:border-slate-800">
          <label htmlFor="recent-briefs-search" className="sr-only">
            Search saved briefs
          </label>
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
              aria-hidden="true"
            />
            <input
              id="recent-briefs-search"
              name="recentBriefsSearch"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search by client text or category..."
              className="w-full rounded-lg border border-slate-300 bg-slate-50 py-2 pl-9 pr-3 text-xs text-slate-900 focus:border-slate-900 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            />
          </div>
        </div>

        <div className="flex-1 space-y-2.5 overflow-y-auto p-5">
          {loading && (
            <div className="flex items-center justify-center gap-2 py-10 text-xs text-slate-500 dark:text-slate-400">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading saved briefs...
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="rounded-lg border border-rose-300 bg-rose-50 px-3 py-2 text-xs text-rose-900 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-200"
            >
              {error}
            </div>
          )}

          {!loading && !error && items.length === 0 && (
            <EmptyState
              icon={FileClock}
              title={query.trim() ? "No briefs match your search" : "No saved briefs yet"}
              hint={
                query.trim()
                  ? "Try a different word from the client’s message."
                  : "Briefs you analyse appear here. Guests keep them for the day; sign in to keep them for good."
              }
            />
          )}

          {!loading &&
            items.map((item) => {
              const isCurrent = item.id === activeAnalysisId;
              return (
                <article
                  key={item.id}
                  className={`rounded-xl border p-3.5 transition ${
                    isCurrent
                      ? "border-slate-900 bg-slate-50 dark:border-sky-400 dark:bg-slate-800"
                      : "border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <span className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                      {item.project_type || item.category.replace(/_/g, " ")}
                    </span>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${signalStyle(
                        item.ready_signal
                      )}`}
                    >
                      {item.ready_signal === "no_critical_blockers"
                        ? "Ready"
                        : item.open_conflict_count > 0
                        ? `${item.open_conflict_count} Conflict`
                        : `${item.open_critical_count} Critical`}
                    </span>
                  </div>

                  <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                    {item.original_text_preview}
                  </p>

                  <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                    <div className="flex items-center gap-2.5">
                      <span className="inline-flex items-center gap-1">
                        <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                        {item.quotes_verified_count}/{item.quotes_total_count} quotes
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        {new Date(item.updated_at).toLocaleDateString()}
                      </span>
                    </div>

                    {confirmDeleteId === item.id ? (
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => void handleDelete(item.id)}
                          className="rounded bg-rose-600 px-2 py-1 text-[11px] font-semibold text-white hover:bg-rose-700"
                        >
                          Confirm
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          className="rounded border border-slate-300 px-2 py-1 text-[11px] font-medium text-slate-600 dark:border-slate-700 dark:text-slate-300"
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          disabled={openingId === item.id}
                          onClick={() => void handleOpen(item.id)}
                          className="inline-flex items-center gap-1 rounded-md bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-white"
                        >
                          <FolderOpen className="h-3 w-3" />
                          {openingId === item.id ? "Opening..." : isCurrent ? "Active" : "Open"}
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(item.id)}
                          aria-label={`Delete brief ${item.project_type || item.id}`}
                          className="rounded-md p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-700 dark:hover:bg-rose-950/60 dark:hover:text-rose-400"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    )}
                  </div>
                </article>
              );
            })}
        </div>
      </div>
    </div>
  );
};