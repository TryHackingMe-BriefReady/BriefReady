import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ClipboardList,
  FileDown,
  FileText,
  GitBranch,
  Loader2,
  Lock,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  createAnalysis,
  deleteAnalysis,
  fetchCategories,
  getAnalysis,
  getProgress,
  patchAnalysis,
  warmUpServer,
} from "./api";
import { AuditTab } from "./components/AuditTab";
import { BriefTab } from "./components/BriefTab";
import { ChecklistTab } from "./components/ChecklistTab";
import { DevFlowTab } from "./components/DevFlowTab";
import { DevPlanModal } from "./components/DevPlanModal";
import { OriginalTextPane } from "./components/OriginalTextPane";
import { QuestionsTab } from "./components/QuestionsTab";
import { SAMPLE_REQUESTS } from "./samples";
import type {
  AnalysisResponse,
  BriefSections,
  CategoryInfo,
  DeliverableItem,
  DevFlowGraph,
  FindingPatchPayload,
  QuestionItem,
} from "./types";

const LAST_ANALYSIS_KEY = "briefready:lastAnalysisId";
const MAX_CHARS = 5000;

const STAGE_LABELS: Record<string, string> = {
  queued: "Preparing analysis...",
  validating_input: "1/8 Validating input...",
  classifying: "2/8 Classifying project category...",
  classifying_and_extracting: "2–4/8 Classifying & extracting quotes in parallel...",
  loading_kb: "3/8 Loading category baseline...",
  extracting_dimensions: "4/8 Extracting requirements & vague terms...",
  comparing_baseline: "5/8 Comparing against category baseline...",
  verifying_evidence: "6/8 Verifying verbatim quotes & offsets...",
  prioritising_and_dependencies: "7/8 Applying priority & dependency rules...",
  generating_outputs: "8/8 Building brief, checklist & questions...",
  completed: "Completed",
};

type RightTab = "audit" | "brief" | "checklist" | "questions";
type WorkspaceView = "review" | "diagram";

export function App() {
  const [inputText, setInputText] = useState("");
  const [lastAttemptText, setLastAttemptText] = useState("");
  const [categories, setCategories] = useState<CategoryInfo[]>([]);
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [progressText, setProgressText] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<RightTab>("audit");
  const [workspaceView, setWorkspaceView] = useState<WorkspaceView>("review");
  const [showDevPlanModal, setShowDevPlanModal] = useState(false);
  const [mobilePane, setMobilePane] = useState<"original" | "review">("review");
  const [activeFindingId, setActiveFindingId] = useState<string | null>(null);
  const [flashFindingId, setFlashFindingId] = useState<string | null>(null);
  const [showPrivacyModal, setShowPrivacyModal] = useState(false);

  const [serverState, setServerState] = useState<"checking" | "waking" | "ready" | "down">(
    "checking"
  );
  const restoredRef = useRef(false);

  // Free-tier hosts sleep when idle: wake the API, tell the user while it boots,
  // then resume the last workspace (URL hash first, then this browser's storage).
  useEffect(() => {
    const wakeTimer = window.setTimeout(
      () => setServerState((s) => (s === "checking" ? "waking" : s)),
      2500
    );
    warmUpServer()
      .then(async () => {
        setServerState("ready");
        fetchCategories()
          .then(setCategories)
          .catch(() => {});
        if (restoredRef.current) return;
        restoredRef.current = true;
        const fromHash = /^#a=([0-9a-f-]{36})$/i.exec(window.location.hash)?.[1];
        let stored: string | null = null;
        try {
          stored = window.localStorage.getItem(LAST_ANALYSIS_KEY);
        } catch {
          stored = null;
        }
        const id = fromHash || stored;
        if (!id) return;
        try {
          const restored = await getAnalysis(id);
          if (restored.pipeline_status === "completed") {
            setAnalysis(restored);
            setInputText(restored.original_text);
          }
        } catch {
          try {
            window.localStorage.removeItem(LAST_ANALYSIS_KEY);
          } catch {
            // storage unavailable: nothing to clean up
          }
        }
      })
      .catch(() => setServerState("down"))
      .finally(() => window.clearTimeout(wakeTimer));
    return () => window.clearTimeout(wakeTimer);
  }, []);

  // Keep the current analysis id in the URL and storage so a refresh never loses work.
  useEffect(() => {
    try {
      if (analysis) {
        window.localStorage.setItem(LAST_ANALYSIS_KEY, analysis.id);
        window.history.replaceState(null, "", `#a=${analysis.id}`);
      } else if (restoredRef.current) {
        window.localStorage.removeItem(LAST_ANALYSIS_KEY);
        window.history.replaceState(null, "", window.location.pathname);
      }
    } catch {
      // storage/history unavailable (private mode): the app still works without resume
    }
  }, [analysis?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const runAnalysisForText = async (textToAnalyze: string) => {
    if (!textToAnalyze.trim()) {
      setErrorMsg("Please paste a client project request before analyzing.");
      return;
    }
    if (textToAnalyze.length > MAX_CHARS) {
      setErrorMsg(`Input exceeds ${MAX_CHARS} characters.`);
      return;
    }

    setLastAttemptText(textToAnalyze);
    setErrorMsg(null);
    setLoading(true);
    setProgressText(STAGE_LABELS.validating_input);

    try {
      const created = await createAnalysis(textToAnalyze, { background: true });
      if (created.pipeline_status === "completed") {
        setAnalysis(created);
        setInputText(created.original_text);
        setActiveFindingId(null);
        setActiveTab("audit");
        return;
      }

      // Poll real pipeline stage progress (up to 120s)
      for (let i = 0; i < 240; i++) {
        await new Promise((r) => window.setTimeout(r, 500));
        const prog = await getProgress(created.id);
        setProgressText(
          STAGE_LABELS[prog.pipeline_stage] ||
            `Step ${prog.pipeline_step}/${prog.pipeline_total_steps}...`
        );
        if (prog.pipeline_status === "completed") {
          const full = await getAnalysis(created.id);
          setAnalysis(full);
          setInputText(full.original_text);
          setActiveFindingId(null);
          setActiveTab("audit");
          return;
        }
        if (prog.pipeline_status === "failed") {
          throw new Error(
            prog.error_message || "Analysis pipeline failed. Please retry."
          );
        }
      }
      throw new Error(
        "Analysis timed out waiting for completion. Please retry."
      );
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Unexpected error analyzing the request.";
      setErrorMsg(msg);
    } finally {
      setLoading(false);
      setProgressText(null);
    }
  };

  const handleAnalyze = async (e?: React.FormEvent) => {
    e?.preventDefault();
    await runAnalysisForText(inputText);
  };

  const handleJumpToQuote = (findingId: string) => {
    setActiveFindingId(findingId);
    setFlashFindingId(findingId);
    setMobilePane("original");
    window.setTimeout(() => {
      const el = document.querySelector(
        `[data-finding-ids*="${findingId}"]`
      ) as HTMLElement | null;
      if (el) {
        el.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }, 50);
    window.setTimeout(() => setFlashFindingId(null), 2200);
  };

  const handleSelectFindingFromLeft = (findingId: string) => {
    setActiveFindingId(findingId);
    setActiveTab("audit");
    setMobilePane("review");
    window.setTimeout(() => {
      const card = document.getElementById(`finding-card-${findingId}`);
      if (card) {
        card.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }, 60);
  };

  const handlePatchFinding = async (patch: FindingPatchPayload) => {
    if (!analysis) return;
    const updated = await patchAnalysis(analysis.id, {
      finding_patches: [patch],
    });
    setAnalysis(updated);
  };

  const handleCategoryOverride = async (newCategory: string) => {
    if (!analysis || newCategory === analysis.classification.category) return;
    setLoading(true);
    setProgressText("Re-evaluating category baseline (Steps 5–8)...");
    setErrorMsg(null);
    try {
      const updated = await patchAnalysis(analysis.id, {
        category_override: newCategory,
      });
      setAnalysis(updated);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to switch category."
      );
    } finally {
      setLoading(false);
      setProgressText(null);
    }
  };

  const handleToggleRecommendedQuestion = async (kbId: string) => {
    if (!analysis) return;
    const nextRec = analysis.recommended.map((r) =>
      r.kb_id === kbId
        ? { ...r, included_in_questions: !r.included_in_questions }
        : r
    );
    const updated = await patchAnalysis(analysis.id, { recommended: nextRec });
    setAnalysis(updated);
  };

  const handleDismissRecommended = async (kbId: string) => {
    if (!analysis) return;
    const nextRec = analysis.recommended.map((r) =>
      r.kb_id === kbId ? { ...r, dismissed: true } : r
    );
    const updated = await patchAnalysis(analysis.id, { recommended: nextRec });
    setAnalysis(updated);
  };

  const handleSaveBriefSection = async (
    key: keyof BriefSections,
    content: string
  ) => {
    if (!analysis) return;
    const updated = await patchAnalysis(analysis.id, {
      brief_patches: { [key]: { content } },
    });
    setAnalysis(updated);
  };

  const handleUpdateDeliverables = async (next: DeliverableItem[]) => {
    if (!analysis) return;
    const updated = await patchAnalysis(analysis.id, { deliverables: next });
    setAnalysis(updated);
  };

  const handleUpdateQuestions = async (next: QuestionItem[]) => {
    if (!analysis) return;
    const updated = await patchAnalysis(analysis.id, { questions: next });
    setAnalysis(updated);
  };

  const handleSaveDevFlow = async (next: DevFlowGraph) => {
    if (!analysis) return;
    const updated = await patchAnalysis(analysis.id, { dev_flow: next });
    setAnalysis(updated);
  };

  const handleRegenerateDevFlow = async () => {
    if (!analysis) return;
    // Clearing edited_by_user flags allows PATCH to rebuild flow from current findings
    const cleared: DevFlowGraph = {
      nodes: analysis.dev_flow.nodes.map((n) => ({
        ...n,
        edited_by_user: false,
        status: n.status === "user_added" ? "tbc" : n.status,
      })),
      edges: analysis.dev_flow.edges,
    };
    await patchAnalysis(analysis.id, { dev_flow: cleared });
    // Trigger deterministic rebuild via empty finding patch
    const rebuilt = await patchAnalysis(analysis.id, { finding_patches: [] });
    setAnalysis(rebuilt);
  };

  const handleDeleteAnalysis = async () => {
    if (!analysis) return;
    await deleteAnalysis(analysis.id);
    setAnalysis(null);
    setActiveFindingId(null);
  };

  const readinessBannerColor =
    analysis?.readiness.ready_signal === "no_critical_blockers"
      ? "border-emerald-200 bg-emerald-50 text-emerald-900"
      : analysis?.readiness.ready_signal === "review_warnings"
      ? "border-amber-200 bg-amber-50 text-amber-900"
      : "border-rose-200 bg-rose-50 text-rose-900";

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Persistent Trust & Privacy Top Bar */}
      <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-950">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 font-medium">
            <ShieldAlert className="h-4 w-4 text-amber-700" aria-hidden="true" />
            <span>
              AI-assisted draft – needs client approval. Never treats unquoted
              assumptions as facts.
            </span>
          </div>
          <button
            type="button"
            onClick={() => setShowPrivacyModal(true)}
            className="inline-flex items-center gap-1 font-medium text-amber-900 underline hover:text-amber-950"
          >
            <Lock className="h-3 w-3" /> Privacy Notice
          </button>
        </div>
      </div>

      {(serverState === "waking" || serverState === "down") && (
        <div
          role="status"
          aria-live="polite"
          className="border-b border-blue-200 bg-blue-50 px-4 py-2 text-xs text-blue-950"
        >
          <div className="mx-auto max-w-7xl">
            {serverState === "waking"
              ? "Waking up the free-tier server - this can take up to a minute the first time. You can keep typing."
              : "Cannot reach the server right now. Please refresh in a minute; your saved analysis will reopen automatically."}
          </div>
        </div>
      )}

      {/* App Header */}
      <header className="border-b border-slate-200 bg-white">
        <div
          className={`mx-auto flex flex-wrap items-center justify-between gap-3 px-4 py-3 ${
            analysis && workspaceView === "diagram" ? "max-w-[1600px]" : "max-w-7xl"
          }`}
        >
          {/* Left Top Section: Brand + New Request / Delete Data */}
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white">
                <FileText className="h-5 w-5" />
              </div>
              <div>
                <h1 className="text-lg font-bold tracking-tight text-slate-900">
                  BriefReady
                </h1>
                <p className="text-xs text-slate-500">
                  Evidence-backed project brief review & client question builder
                </p>
              </div>
            </div>

            {analysis && (
              <div className="flex items-center gap-2 sm:border-l sm:border-slate-200 sm:pl-3">
                <button
                  type="button"
                  onClick={() => {
                    setAnalysis(null);
                    setActiveFindingId(null);
                    setWorkspaceView("review");
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> New Request
                </button>
                <button
                  type="button"
                  onClick={handleDeleteAnalysis}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-medium text-rose-800 hover:bg-rose-100"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Delete My Data
                </button>
              </div>
            )}
          </div>

          {/* Right Top Section: Workspace Switcher + Doc/PDF */}
          <div className="flex flex-wrap items-center gap-2">
            {analysis && (
              <>
                <div
                  role="group"
                  aria-label="Workspace view mode"
                  className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5"
                >
                  <button
                    type="button"
                    onClick={() => setWorkspaceView("review")}
                    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                      workspaceView === "review"
                        ? "bg-white text-slate-900 shadow-sm"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    <ClipboardList className="h-3.5 w-3.5" />
                    Brief & Audit
                  </button>
                  <button
                    type="button"
                    onClick={() => setWorkspaceView("diagram")}
                    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                      workspaceView === "diagram"
                        ? "bg-white text-slate-900 shadow-sm"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    <GitBranch className="h-3.5 w-3.5" />
                    Dev Diagram ({analysis.dev_flow?.nodes?.length || 0})
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => setShowDevPlanModal(true)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  <FileDown className="h-3.5 w-3.5" /> Doc / PDF
                </button>
              </>
            )}
          </div>
        </div>
      </header>

      <main
        className={`mx-auto px-4 py-6 ${
          analysis && workspaceView === "diagram" ? "max-w-[1600px]" : "max-w-7xl"
        }`}
      >
        {errorMsg && (
          <div
            role="alert"
            className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900"
          >
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0 text-rose-600" />
              <span>{errorMsg}</span>
            </div>
            <button
              type="button"
              onClick={() => runAnalysisForText(lastAttemptText || inputText)}
              className="rounded-md border border-rose-300 bg-white px-3 py-1 text-xs font-semibold text-rose-800 hover:bg-rose-100"
            >
              Retry
            </button>
          </div>
        )}

        {/* Input Form (shown before analysis or when starting a new one) */}
        {!analysis && (
          <section
            aria-label="Paste client project request"
            className="mx-auto max-w-3xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Paste Client Project Request
                </h2>
                <p className="text-xs text-slate-500">
                  Original wording is stored unchanged for verbatim quote
                  verification.
                </p>
              </div>

              <label className="text-xs text-slate-600">
                <span className="sr-only">Load sample request</span>
                <select
                  aria-label="Load sample request"
                  value=""
                  onChange={(e) => {
                    const sample = SAMPLE_REQUESTS.find(
                      (s) => s.id === e.target.value
                    );
                    if (sample) {
                      setInputText(sample.text);
                      setErrorMsg(null);
                    }
                  }}
                  className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100"
                >
                  <option value="" disabled>
                    Load a sample request...
                  </option>
                  {SAMPLE_REQUESTS.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.label}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <form onSubmit={handleAnalyze} className="mt-4 space-y-3">
              <div>
                <label htmlFor="client-request-input" className="sr-only">
                  Client project request text
                </label>
                <textarea
                  id="client-request-input"
                  rows={9}
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  placeholder="Paste the client's email, chat message, or discovery notes here..."
                  className="w-full rounded-xl border border-slate-300 p-3.5 text-sm leading-relaxed text-slate-900 focus:border-slate-900 focus:outline-none"
                />
                <div className="mt-1.5 flex items-center justify-between text-xs text-slate-500">
                  <span>No external integrations; API keys stay server-side.</span>
                  <span
                    className={
                      inputText.length > MAX_CHARS
                        ? "font-semibold text-rose-600"
                        : ""
                    }
                  >
                    {inputText.length} / {MAX_CHARS} chars
                  </span>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <div className="text-xs text-slate-500">
                  {loading && progressText && (
                    <span className="inline-flex items-center gap-2 font-medium text-slate-700">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      {progressText}
                    </span>
                  )}
                </div>

                <button
                  type="submit"
                  disabled={loading || !inputText.trim() || inputText.length > MAX_CHARS}
                  className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-slate-800 disabled:opacity-50"
                >
                  {loading ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Analyzing...
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-4 w-4" />
                      Analyze Request
                    </>
                  )}
                </button>
              </div>
            </form>
          </section>
        )}

        {/* Split-Pane Review Workspace */}
        {analysis && (
          <div className="space-y-4">
            {/* Mobile Pane Switcher */}
            <div className="flex rounded-xl border border-slate-200 bg-white p-1 lg:hidden">
              <button
                type="button"
                onClick={() => setMobilePane("original")}
                className={`flex-1 rounded-lg py-2 text-xs font-semibold ${
                  mobilePane === "original"
                    ? "bg-slate-900 text-white"
                    : "text-slate-600"
                }`}
              >
                Original Request
              </button>
              <button
                type="button"
                onClick={() => setMobilePane("review")}
                className={`flex-1 rounded-lg py-2 text-xs font-semibold ${
                  mobilePane === "review"
                    ? "bg-slate-900 text-white"
                    : "text-slate-600"
                }`}
              >
                Review & Brief
              </button>
            </div>

            {analysis.notices && analysis.notices.length > 0 && (
              <div
                role="status"
                className="mb-4 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-950"
              >
                <strong className="font-semibold">Reduced-quality mode: </strong>
                {analysis.notices.join(" ")}
              </div>
            )}
            {analysis.source === "cache" && (
              <div
                role="status"
                className="mb-4 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs text-slate-600"
              >
                Loaded instantly from a saved result of an identical request (no AI quota
                used). Your edits are private to this copy.
              </div>
            )}

            <div
              className={`grid gap-6 ${
                workspaceView === "diagram" ? "lg:grid-cols-12" : "lg:grid-cols-12"
              }`}
            >
              {/* LEFT PANE: Sticky Original Text */}
              <div
                className={`${
                  workspaceView === "diagram" ? "lg:col-span-4" : "lg:col-span-5"
                } ${mobilePane === "original" ? "block" : "hidden lg:block"}`}
              >
                <OriginalTextPane
                  originalText={analysis.original_text}
                  findings={analysis.findings}
                  warnings={analysis.warnings}
                  quotesVerifiedCount={analysis.quotes_verified_count}
                  quotesTotalCount={analysis.quotes_total_count}
                  activeFindingId={activeFindingId}
                  flashFindingId={flashFindingId}
                  rerunning={loading}
                  maxChars={MAX_CHARS}
                  onSelectFinding={handleSelectFindingFromLeft}
                  onRerunWithText={runAnalysisForText}
                />
              </div>

              {/* RIGHT PANE: Full-Screen Dev Diagram OR Brief & Audit Tabs */}
              {workspaceView === "diagram" ? (
                <div
                  className={`lg:col-span-8 ${
                    mobilePane === "review" ? "block" : "hidden lg:block"
                  }`}
                >
                  <DevFlowTab
                    analysisId={analysis.id}
                    category={analysis.classification.category}
                    graph={analysis.dev_flow}
                    onSaveGraph={handleSaveDevFlow}
                    onRegenerateFromBrief={handleRegenerateDevFlow}
                  />
                </div>
              ) : (
                <div
                  className={`space-y-4 lg:col-span-7 ${
                    mobilePane === "review" ? "block" : "hidden lg:block"
                  }`}
                >
                {/* Category Header + Readiness Signal */}
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                          Category
                        </span>
                        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                          Confidence: {Math.round(analysis.classification.confidence * 100)}%
                        </span>
                        {analysis.classification.category_overridden && (
                          <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-blue-800">
                            Overridden
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-sm font-semibold text-slate-900">
                        {analysis.classification.project_type ||
                          analysis.classification.category}
                      </p>
                    </div>

                    <label className="flex items-center gap-2 text-xs text-slate-600">
                      <span>Override category:</span>
                      <select
                        aria-label="Override project category"
                        disabled={loading}
                        value={analysis.classification.category}
                        onChange={(e) => handleCategoryOverride(e.target.value)}
                        className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-900"
                      >
                        {categories.length > 0 ? (
                          categories.map((c) => (
                            <option key={c.id} value={c.id}>
                              {c.name}
                            </option>
                          ))
                        ) : (
                          <option value={analysis.classification.category}>
                            {analysis.classification.category}
                          </option>
                        )}
                      </select>
                    </label>
                  </div>

                  {loading && progressText && (
                    <div className="mt-3 flex items-center gap-2 text-xs font-medium text-blue-700">
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>{progressText}</span>
                    </div>
                  )}

                  {/* Readiness Bar */}
                  <div
                    className={`mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs ${readinessBannerColor}`}
                  >
                    <span className="font-semibold">
                      Signal: {analysis.readiness.status_label}
                    </span>
                    <div className="flex flex-wrap gap-2 font-medium">
                      <span>Confirmed: {analysis.readiness.confirmed_count}</span>
                      <span>· Unclear: {analysis.readiness.open_unclear_count}</span>
                      <span>· Missing: {analysis.readiness.open_missing_count}</span>
                      <span>· Conflicts: {analysis.readiness.open_conflict_count}</span>
                    </div>
                  </div>
                </div>

                {/* Right-Pane Tabs */}
                <div
                  role="tablist"
                  aria-label="Review workspace sections"
                  className="flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-white p-1.5"
                >
                  {(
                    [
                      { id: "audit", label: `Audit (${analysis.findings.length})` },
                      { id: "brief", label: "Brief" },
                      {
                        id: "checklist",
                        label: `Checklist (${analysis.deliverables.length})`,
                      },
                      {
                        id: "questions",
                        label: `Questions (${analysis.questions.filter((q) => q.included).length})`,
                      },
                    ] as const
                  ).map((t) => (
                    <button
                      key={t.id}
                      role="tab"
                      aria-selected={activeTab === t.id}
                      type="button"
                      onClick={() => setActiveTab(t.id)}
                      className={`flex-1 rounded-lg px-3 py-2 text-xs font-semibold transition ${
                        activeTab === t.id
                          ? "bg-slate-900 text-white"
                          : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                      }`}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>

                {activeTab === "audit" && (
                  <AuditTab
                    findings={analysis.findings}
                    coverage={analysis.coverage}
                    recommended={analysis.recommended}
                    dependencyHints={analysis.dependency_hints}
                    activeFindingId={activeFindingId}
                    onJumpToQuote={handleJumpToQuote}
                    onPatchFinding={handlePatchFinding}
                    onToggleRecommendedQuestion={handleToggleRecommendedQuestion}
                    onDismissRecommended={handleDismissRecommended}
                  />
                )}

                {activeTab === "brief" && (
                  <BriefTab
                    analysis={analysis}
                    onSaveSection={handleSaveBriefSection}
                  />
                )}

                {activeTab === "checklist" && (
                  <ChecklistTab
                    items={analysis.deliverables}
                    onUpdateDeliverables={handleUpdateDeliverables}
                  />
                )}

                {activeTab === "questions" && (
                  <QuestionsTab
                    questions={analysis.questions}
                    onUpdateQuestions={handleUpdateQuestions}
                  />
                )}
              </div>
              )}
            </div>
          </div>
        )}
      </main>

      {showDevPlanModal && analysis && (
        <DevPlanModal
          analysisId={analysis.id}
          category={analysis.classification.category}
          graph={analysis.dev_flow}
          onClose={() => setShowDevPlanModal(false)}
        />
      )}

      {/* Privacy Notice Modal */}
      {showPrivacyModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="privacy-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 id="privacy-title" className="text-base font-bold text-slate-900">
              Privacy & Data Handling Notice
            </h2>
            <ul className="mt-3 list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-slate-700">
              <li>
                Pasted project requests are stored in the app database solely so you
                can review, edit, and resume your brief (the last one reopens in this
                browser).
              </li>
              <li>
                <strong>Your request text is sent to Google's Gemini API</strong> to
                produce the analysis. Do not paste confidential data you are not allowed
                to share.
              </li>
              <li>
                Identical requests may be answered from a temporary saved result (up to
                14 days) to save AI quota. Deleting your analysis also deletes that copy.
                Failed analyses are removed automatically after a day.
              </li>
              <li>
                LLM API keys remain strictly on the backend server and are never
                exposed to the browser.
              </li>
              <li>
                No email, chat or file integrations are enabled, and nothing is ever
                sent to your client automatically.
              </li>
              <li>
                Click <strong>Delete My Data</strong> at any time to permanently
                remove the stored request and analysis.
              </li>
            </ul>
            <div className="mt-4 flex justify-end">
              <button
                type="button"
                onClick={() => setShowPrivacyModal(false)}
                className="rounded-lg bg-slate-900 px-4 py-1.5 text-xs font-semibold text-white"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
