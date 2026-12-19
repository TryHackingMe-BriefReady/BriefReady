import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Eraser,
  FileDown,
  FileText,
  GitBranch,
  History,
  Home,
  Loader2,
  Lock,
  Moon,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Sun,
  Trash2,
  Upload,
} from "lucide-react";
import {
  addClientReply,
  createAnalysis,
  deleteAnalysis,
  extractUploadedText,
  fetchCategories,
  getAnalysis,
  getProgress,
  patchAnalysis,
  friendlyMessage,
  warmUpServer,
} from "./api";
import { analyseShareReply, getShare } from "./shareApi";
import { loadReadReplyIds, saveReadReplyIds, unreadCount } from "./utils/unreadReplies";
import { AuditTab } from "./components/AuditTab";
import { AuthMenu } from "./components/AuthMenu";
import { WelcomePage } from "./components/WelcomePage";
import { HelpMenu } from "./components/HelpMenu";
import { JourneyBar } from "./components/JourneyBar";
import { QuickTour } from "./components/QuickTour";
import { ReadinessCard } from "./components/ReadinessCard";
import { journey, readinessView, type TabId } from "./utils/guidance";
import { markTourDone, resetTour, tourDone } from "./tour";
import { markWelcomeSeen, shouldShowWelcome } from "./welcome";
import { BriefTab } from "./components/BriefTab";
import { ChecklistTab } from "./components/ChecklistTab";
import { DevFlowTab } from "./components/DevFlowTab";
import { DevPlanModal } from "./components/DevPlanModal";
import { HandoffTab } from "./components/HandoffTab";
import { OriginalTextPane } from "./components/OriginalTextPane";
import { PipelineStepper } from "./components/PipelineStepper";
import { QuestionsTab } from "./components/QuestionsTab";
import { RepliesTab } from "./components/RepliesTab";
import { RecentBriefsDrawer } from "./components/RecentBriefsDrawer";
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

const MAX_CHARS = 5000;
const LAST_ANALYSIS_KEY = "briefready:lastAnalysisId";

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

type RightTab = "audit" | "brief" | "checklist" | "questions" | "replies" | "handoff";
type WorkspaceView = "review" | "diagram";

export function App({ authError }: { authError?: string | null }) {
  const [inputText, setInputText] = useState("");
  const [lastAttemptText, setLastAttemptText] = useState("");
  const [categories, setCategories] = useState<CategoryInfo[]>([]);
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [progressStep, setProgressStep] = useState(1);
  const [progressText, setProgressText] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [errorCanRetry, setErrorCanRetry] = useState(false);
  const [toast, setToast] = useState<{ msg: string; undo?: () => void } | null>(null);
  const [visitedTabs, setVisitedTabs] = useState<ReadonlySet<TabId>>(new Set(["audit"]));
  const [tourStep, setTourStep] = useState<number | null>(null);
  const [hiddenIds, setHiddenIds] = useState<ReadonlySet<string>>(new Set());
  const toastExpireRef = useRef<(() => void) | null>(null);
  const pendingDeleteRef = useRef<(() => Promise<void>) | null>(null);
  const [activeTab, setActiveTab] = useState<RightTab>("audit");
  const [workspaceView, setWorkspaceView] = useState<WorkspaceView>("review");
  const [showDevPlanModal, setShowDevPlanModal] = useState(false);
  const [showHistoryDrawer, setShowHistoryDrawer] = useState(false);
  const [showWelcome, setShowWelcome] = useState(() => !authError && shouldShowWelcome());
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [deletingData, setDeletingData] = useState(false);
  const [uploadingFile, setUploadingFile] = useState(false);
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    try {
      return window.localStorage.getItem("briefready-theme") === "dark"
        ? "dark"
        : "light";
    } catch {
      return "light";
    }
  });
  const [mobilePane, setMobilePane] = useState<"original" | "review">("review");
  const [activeFindingId, setActiveFindingId] = useState<string | null>(null);
  const [flashFindingId, setFlashFindingId] = useState<string | null>(null);
  const [showPrivacyModal, setShowPrivacyModal] = useState(false);
  const [replySubmitting, setReplySubmitting] = useState(false);
  const [replyError, setReplyError] = useState<string | null>(null);
  const [analysingPendingId, setAnalysingPendingId] = useState<string | null>(null);
  const [pendingReplyError, setPendingReplyError] = useState<string | null>(null);
  useEffect(() => {
    setReplyError(null);
    setPendingReplyError(null);
    setAnalysingPendingId(null);
  }, [analysis?.id]);

  // Client-link replies the engineer has opened (drives the "new" badge on the Replies tab).
  const [readReplyIds, setReadReplyIds] = useState<Set<string>>(() => loadReadReplyIds());
  const markReplyRead = (id: string) => {
    setReadReplyIds((prev) => {
      if (prev.has(id)) return prev;
      const next = new Set(prev);
      next.add(id);
      saveReadReplyIds(next);
      return next;
    });
  };
  const unreadReplies = unreadCount(analysis?.pending_replies, readReplyIds);

  // Notice a client's answers within seconds, whichever tab is open (not only the Questions tab).
  const pendingCountRef = useRef(0);
  pendingCountRef.current = analysis?.pending_replies?.length ?? 0;
  useEffect(() => {
    const id = analysis?.id;
    if (!id || analysis?.pipeline_status !== "completed") return;
    let stopped = false;
    const check = async () => {
      if (stopped || document.hidden) return;
      try {
        const status = await getShare(id);
        if (stopped || !status) return;
        if ((status.pending_count ?? 0) !== pendingCountRef.current) {
          const fresh = await getAnalysis(id);
          if (!stopped) setAnalysis((prev) => (prev && prev.id === id ? fresh : prev));
        }
      } catch {
        /* a failed check is harmless: the next one tries again */
      }
    };
    const timer = window.setInterval(() => void check(), 12000);
    const onVisible = () => {
      if (!document.hidden) void check();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      stopped = true;
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [analysis?.id, analysis?.pipeline_status]);
  const [serverState, setServerState] = useState<
    "checking" | "waking" | "ready" | "down"
  >("checking");
  const restoredRef = useRef(false);
  const privacyCloseBtnRef = useRef<HTMLButtonElement | null>(null);
  const deleteCancelBtnRef = useRef<HTMLButtonElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const toastTimerRef = useRef<number | null>(null);
  const tabRefs = useRef<Record<RightTab, HTMLButtonElement | null>>({
    audit: null,
    brief: null,
    checklist: null,
    questions: null,
    replies: null,
    handoff: null,
  });

  // A message with an undo stays longer. `onExpire` runs when its undo window closes.
  const showToast = (msg: string, undo?: () => void, onExpire?: () => void) => {
    toastExpireRef.current?.();
    toastExpireRef.current = onExpire ?? null;
    setToast({ msg, undo });
    if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
    toastTimerRef.current = window.setTimeout(
      () => {
        toastExpireRef.current?.();
        toastExpireRef.current = null;
        setToast(null);
      },
      undo ? 6500 : 2600
    );
  };

  const runUndo = () => {
    const undo = toast?.undo;
    toastExpireRef.current = null;
    if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
    setToast(null);
    undo?.();
  };

  const flushPendingDelete = () => {
    const run = pendingDeleteRef.current;
    pendingDeleteRef.current = null;
    if (run) void run().catch(() => {});
  };

  // Hide at once, delete for good only when the undo window closes.
  const deferDelete = (label: string, id: string, commit: () => Promise<void>) => {
    showToast(
      label,
      () => {
        pendingDeleteRef.current = null;
        setHiddenIds((s) => {
          const next = new Set(s);
          next.delete(id);
          return next;
        });
      },
      flushPendingDelete
    );
    pendingDeleteRef.current = commit;
    setHiddenIds((s) => new Set(s).add(id));
  };

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    try {
      window.localStorage.setItem("briefready-theme", theme);
    } catch {
      // ignore storage failure
    }
  }, [theme]);

  useEffect(() => {
    if (!showDeleteConfirm) return;
    const prevFocused = document.activeElement as HTMLElement | null;
    deleteCancelBtnRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setShowDeleteConfirm(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      prevFocused?.focus();
    };
  }, [showDeleteConfirm]);

  useEffect(() => {
    if (!showPrivacyModal) return;
    const prevFocused = document.activeElement as HTMLElement | null;
    privacyCloseBtnRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setShowPrivacyModal(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      prevFocused?.focus();
    };
  }, [showPrivacyModal]);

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
          .catch(() => {
            // Non-fatal on initial load; health banner or retry covers API outage
          });
        if (restoredRef.current) return;
        restoredRef.current = true;
        const fromHash = /^#a=([0-9a-f-]{36})$/i.exec(
          window.location.hash
        )?.[1];
        let stored: string | null = null;
        try {
          stored = window.sessionStorage.getItem(LAST_ANALYSIS_KEY);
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
            window.sessionStorage.removeItem(LAST_ANALYSIS_KEY);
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
        window.sessionStorage.setItem(LAST_ANALYSIS_KEY, analysis.id);
        window.history.replaceState(null, "", `#a=${analysis.id}`);
      } else if (restoredRef.current) {
        window.sessionStorage.removeItem(LAST_ANALYSIS_KEY);
        window.history.replaceState(null, "", window.location.pathname);
      }
    } catch {
      // storage/history unavailable (private mode): the app still works without resume
    }
  }, [analysis?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const runAnalysisForText = async (textToAnalyze: string) => {
    if (!textToAnalyze.trim()) {
      setErrorMsg("Please paste a client project request before analyzing.");
      setErrorCanRetry(false);
      return;
    }
    if (textToAnalyze.length > MAX_CHARS) {
      setErrorMsg(`Input exceeds ${MAX_CHARS} characters.`);
      setErrorCanRetry(false);
      return;
    }

    setLastAttemptText(textToAnalyze);
    setErrorMsg(null);
    setErrorCanRetry(false);
    setLoading(true);
    setProgressStep(1);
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
        setProgressStep(prog.pipeline_step || 1);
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
            prog.error_message
              ? friendlyMessage(500, prog.error_message)
              : "The analysis could not be finished. Please try again."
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
      setErrorCanRetry(true);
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

  const runSafePatch = async (
    payload: Parameters<typeof patchAnalysis>[1],
    fallbackError: string,
    rethrow = false,
    successToast?: string
  ) => {
    if (!analysis) return;
    setErrorMsg(null);
    setErrorCanRetry(false);
    try {
      const updated = await patchAnalysis(analysis.id, payload);
      setAnalysis(updated);
      if (successToast) showToast(successToast);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : fallbackError);
      setErrorCanRetry(false);
      if (rethrow) throw err;
    }
  };

  const handlePatchFinding = async (patch: FindingPatchPayload) => {
    await runSafePatch(
      { finding_patches: [patch] },
      "Failed to update finding.",
      true,
      "Finding updated."
    );
  };

  const handleCategoryOverride = async (newCategory: string) => {
    if (!analysis || newCategory === analysis.classification.category) return;
    setLoading(true);
    setProgressText("Re-evaluating category baseline (Steps 5–8)...");
    setErrorMsg(null);
    setErrorCanRetry(false);
    try {
      const updated = await patchAnalysis(analysis.id, {
        category_override: newCategory,
      });
      setAnalysis(updated);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to switch category."
      );
      setErrorCanRetry(false);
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
    await runSafePatch(
      { recommended: nextRec },
      "Failed to update recommended item."
    );
  };

  const handleDismissRecommended = async (kbId: string) => {
    if (!analysis) return;
    const nextRec = analysis.recommended.map((r) =>
      r.kb_id === kbId ? { ...r, dismissed: true } : r
    );
    await runSafePatch(
      { recommended: nextRec },
      "Failed to dismiss recommended item."
    );
  };

  const handleSaveBriefSection = async (
    key: keyof BriefSections,
    content: string
  ) => {
    await runSafePatch(
      { brief_patches: { [key]: { content } } },
      "Failed to save brief section.",
      true
    );
  };

  const handleUpdateDeliverables = async (next: DeliverableItem[]) => {
    await runSafePatch(
      { deliverables: next },
      "Failed to update deliverables checklist."
    );
  };

  /** Analyse a client's follow-up (v2, v3...) against the locked baseline. */
  const handleAddReply = async (text: string): Promise<boolean> => {
    if (!analysis) return false;
    setReplySubmitting(true);
    setReplyError(null);
    try {
      const updated = await addClientReply(analysis.id, text);
      setAnalysis(updated);
      showToast(`Client reply v${updated.current_version ?? 2} analysed`);
      return true;
    } catch (err) {
      setReplyError(
        err instanceof Error
          ? err.message
          : "Could not analyse the client reply. Please try again."
      );
      return false;
    } finally {
      setReplySubmitting(false);
    }
  };

  /** Analyse a client reply that arrived through a share link. */
  const handleAnalysePendingReply = async (submissionId: string) => {
    if (!analysis) return;
    setAnalysingPendingId(submissionId);
    setPendingReplyError(null);
    try {
      const updated = await analyseShareReply(analysis.id, submissionId);
      setAnalysis(updated);
      showToast(`Client reply v${updated.current_version ?? 2} analysed`);
    } catch (err) {
      setPendingReplyError(
        err instanceof Error
          ? err.message
          : "Could not analyse the client reply. Please try again."
      );
    } finally {
      setAnalysingPendingId(null);
    }
  };

  const handleUpdateQuestions = async (next: QuestionItem[]) => {
    await runSafePatch(
      { questions: next },
      "Failed to update client questions."
    );
  };

  const handleSaveDevFlow = async (next: DevFlowGraph) => {
    await runSafePatch({ dev_flow: next }, "Failed to save development diagram.");
  };

  const handleRegenerateDevFlow = async () => {
    if (!analysis) return;
    setErrorMsg(null);
    setErrorCanRetry(false);
    try {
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
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to regenerate diagram."
      );
      setErrorCanRetry(false);
    }
  };

  const handleDeleteAnalysis = async () => {
    if (!analysis) return;
    setDeletingData(true);
    setErrorMsg(null);
    setErrorCanRetry(false);
    try {
      await deleteAnalysis(analysis.id);
      setAnalysis(null);
      setActiveFindingId(null);
      setShowDeleteConfirm(false);
      showToast("Analysis permanently deleted.");
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to delete analysis data."
      );
      setErrorCanRetry(false);
    } finally {
      setDeletingData(false);
    }
  };

  const handleOpenSavedAnalysis = async (id: string) => {
    setErrorMsg(null);
    setErrorCanRetry(false);
    try {
      const loaded = await getAnalysis(id);
      setAnalysis(loaded);
      setInputText(loaded.original_text);
      setActiveFindingId(null);
      setWorkspaceView("review");
      setActiveTab("audit");
      showToast("Loaded saved brief.");
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to load saved brief."
      );
    }
  };

  const handleUploadFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setErrorMsg(null);
    setErrorCanRetry(false);
    setUploadingFile(true);
    try {
      const lower = file.name.toLowerCase();
      if (lower.endsWith(".txt") || lower.endsWith(".md") || lower.endsWith(".csv") || lower.endsWith(".log")) {
        const text = (await file.text()).trim();
        if (!text) throw new Error("Uploaded file is empty.");
        const clipped = text.slice(0, MAX_CHARS);
        setInputText(clipped);
        showToast(
          text.length > MAX_CHARS
            ? `Loaded ${file.name} (trimmed to ${MAX_CHARS} chars).`
            : `Loaded ${file.name}.`
        );
      } else {
        const buffer = await file.arrayBuffer();
        const bytes = new Uint8Array(buffer);
        let binary = "";
        for (let i = 0; i < bytes.length; i += 8192) {
          binary += String.fromCharCode(...bytes.subarray(i, i + 8192));
        }
        const b64 = window.btoa(binary);
        const extracted = await extractUploadedText(file.name, b64);
        setInputText(extracted.text);
        showToast(
          extracted.truncated
            ? `Loaded ${extracted.filename} (trimmed to ${MAX_CHARS} chars).`
            : `Loaded ${extracted.filename}.`
        );
      }
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Could not read uploaded file."
      );
    } finally {
      setUploadingFile(false);
    }
  };

  useEffect(() => {
    setVisitedTabs((s) => (s.has(activeTab) ? s : new Set(s).add(activeTab)));
  }, [activeTab]);

  useEffect(() => {
    setVisitedTabs(new Set(["audit"]));
    return () => flushPendingDelete(); // never lose a removal when leaving a brief
  }, [analysis?.id]);

  // First visit to the results: offer three short tips, once.
  useEffect(() => {
    if (analysis && !loading && !showWelcome && workspaceView === "review" && tourStep === null && !tourDone()) {
      setTourStep(0);
    }
  }, [analysis?.id, loading, showWelcome, workspaceView, tourStep]);

  useEffect(() => {
    if (tourStep === null) return;
    setMobilePane(tourStep === 0 ? "original" : "review");
    if (tourStep === 1) setActiveTab("audit");
  }, [tourStep]);

  const goTab = (tab: TabId) => {
    setWorkspaceView("review");
    setMobilePane("review");
    setActiveTab(tab);
    window.setTimeout(
      () => document.getElementById(`tab-${tab}`)?.scrollIntoView({ block: "nearest" }),
      60
    );
  };

  const replayTips = () => {
    resetTour(); // the tips will also start by themselves on the next results screen
    if (!analysis) {
      showToast("The tips point at your results. Analyse a request and they will start.");
      return;
    }
    setWorkspaceView("review");
    setTourStep(0);
  };

  const readiness = analysis ? readinessView(analysis) : null;
  const steps = analysis ? journey(analysis, visitedTabs) : [];

  const closeWelcome = (sample = false) => {
    markWelcomeSeen();
    setShowWelcome(false);
    if (sample) setInputText(SAMPLE_REQUESTS[1].text);
    window.scrollTo(0, 0);
  };
  if (showWelcome) {
    return (
      <WelcomePage
        onStart={() => closeWelcome()}
        onTrySample={() => closeWelcome(true)}
        theme={theme}
        onToggleTheme={() => setTheme((prev) => (prev === "light" ? "dark" : "light"))}
      />
    );
  }

  const headerUtilities = (
            <div className="ml-auto flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setShowWelcome(true)}
                aria-label="Home page"
                title="Back to the home page"
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
              >
                <Home className="h-4 w-4" aria-hidden="true" />
              </button>
              <AuthMenu initialError={authError} />
              <button
                type="button"
                onClick={() => setShowHistoryDrawer(true)}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                title="Open saved recent briefs"
              >
                <History className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Recent Briefs</span>
              </button>

              {analysis && (
                <button
                  type="button"
                  onClick={() => setShowDeleteConfirm(true)}
                  aria-label="Delete My Data"
                  title="Delete My Data"
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[#f5c6c2] bg-white px-2.5 text-xs font-medium text-[#b42318] hover:bg-[#fdecea] dark:border-rose-800 dark:text-rose-300 dark:hover:bg-rose-950/50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span className="hidden md:inline">Delete Data</span>
                </button>
              )}

              <HelpMenu onTips={replayTips} />

              <button
                type="button"
                onClick={() =>
                  setTheme((prev) => (prev === "light" ? "dark" : "light"))
                }
                aria-label={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
                title={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
              >
                {theme === "light" ? (
                  <Moon className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Sun className="h-4 w-4 text-amber-400" aria-hidden="true" />
                )}
              </button>
            </div>
  );

  return (
    <div className="min-h-screen bg-[#f4f3ee] text-[#14213d] dark:bg-[#020617] dark:text-slate-100">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-[#14213d] focus:px-3 focus:py-2 focus:text-xs focus:font-semibold focus:text-white"
      >
        Skip to main content
      </a>
      {/* Persistent Trust & Privacy Top Bar */}
      <div className="border-b border-[#efe4c4] bg-[#fff4d6] px-4 py-2 text-xs text-[#6e4e04] dark:border-amber-900/60 dark:bg-amber-950/50 dark:text-amber-200">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 font-medium">
            <ShieldAlert className="h-4 w-4 text-[#8c6406] dark:text-amber-300" aria-hidden="true" />
            <span>
              AI-assisted draft – needs client approval. Never treats unquoted
              assumptions as facts.
            </span>
          </div>
          <button
            type="button"
            onClick={() => setShowPrivacyModal(true)}
            className="inline-flex items-center gap-1 font-medium text-[#6e4e04] underline hover:text-[#4d3602] dark:text-amber-200 dark:hover:text-amber-100"
          >
            <Lock className="h-3 w-3" /> Privacy Notice
          </button>
        </div>
      </div>

      {(serverState === "waking" || serverState === "down") && (
        <div
          role="status"
          aria-live="polite"
          className="border-b border-blue-200 bg-blue-50 px-4 py-2 text-xs text-blue-950 dark:border-blue-900/60 dark:bg-blue-950/50 dark:text-blue-200"
        >
          <div className="mx-auto max-w-7xl">
            {serverState === "waking"
              ? "Waking up the free-tier server - this can take up to a minute the first time. You can keep typing."
              : "Cannot reach the server right now. Please refresh in a minute; your saved analysis will reopen automatically."}
          </div>
        </div>
      )}

      {/* App Header: brand on the first line; on the second line the request tools sit left and the account/utility buttons sit right */}
      <header className="border-b border-slate-200 bg-white">
        <div
          className={`mx-auto px-4 py-3 ${
            analysis && workspaceView === "diagram" ? "max-w-[1600px]" : "max-w-7xl"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#14213d] text-white dark:bg-slate-800">
                <FileText className="h-5 w-5" />
              </div>
              <div>
                <h1 className="text-lg font-bold tracking-tight text-[#14213d] dark:text-slate-100">
                  BriefReady
                </h1>
                <p className="text-xs text-slate-500">
                  Evidence-backed project brief review & client question builder
                </p>
              </div>
            </div>
            {!analysis && headerUtilities}
          </div>

          {analysis && (
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setAnalysis(null);
                    setActiveFindingId(null);
                    setWorkspaceView("review");
                  }}
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> New Request
                </button>
                <div
                  role="group"
                  aria-label="Workspace view mode"
                  className="inline-flex h-8 items-center rounded-lg border border-[#e2dfd7] bg-[#e9e7df] p-0.5 dark:border-slate-700 dark:bg-slate-800"
                >
                  <button
                    type="button"
                    onClick={() => setWorkspaceView("review")}
                    className={`inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-xs font-semibold transition ${
                      workspaceView === "review"
                        ? "bg-white text-[#14213d] shadow-sm dark:text-slate-100"
                        : "text-slate-600 hover:text-[#14213d] dark:hover:text-slate-100"
                    }`}
                  >
                    <ClipboardList className="h-3.5 w-3.5" />
                    Review
                  </button>
                  <button
                    type="button"
                    onClick={() => setWorkspaceView("diagram")}
                    className={`inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-xs font-semibold transition ${
                      workspaceView === "diagram"
                        ? "bg-white text-[#14213d] shadow-sm dark:text-slate-100"
                        : "text-slate-600 hover:text-[#14213d] dark:hover:text-slate-100"
                    }`}
                  >
                    <GitBranch className="h-3.5 w-3.5" />
                    Project flow ({analysis.dev_flow?.nodes?.length || 0})
                  </button>
                </div>


                <button
                  type="button"
                  onClick={() => setShowDevPlanModal(true)}
                  title="Download the project document (Word or PDF)"
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#0e7c7b] px-3 text-xs font-semibold text-white hover:bg-[#0a5f5e]"
                >
                  <FileDown className="h-3.5 w-3.5" /> Export
                </button>
              </div>
              {headerUtilities}
            </div>
          )}
        </div>
      </header>

      <main
        id="main-content"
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
              <AlertTriangle className="h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
              <span>{errorMsg}</span>
            </div>
            <div className="flex items-center gap-2">
              {errorCanRetry && (
                <button
                  type="button"
                  onClick={() => runAnalysisForText(lastAttemptText || inputText)}
                  className="rounded-md border border-rose-300 bg-white px-3 py-1 text-xs font-semibold text-rose-800 hover:bg-rose-100"
                >
                  Retry
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  setErrorMsg(null);
                  setErrorCanRetry(false);
                }}
                className="rounded-md border border-rose-200 bg-white px-2.5 py-1 text-xs font-medium text-rose-800 hover:bg-rose-100"
              >
                Dismiss
              </button>
            </div>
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

              <label htmlFor="sample-request-select" className="w-full text-xs text-slate-600 sm:w-auto">
                <span className="sr-only">Load sample request</span>
                <select
                  id="sample-request-select"
                  name="sampleRequestSelect"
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
                  className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100"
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
                  name="clientRequestInput"
                  rows={9}
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  placeholder="Paste the client's email, chat message, or discovery notes here..."
                  className="w-full rounded-xl border border-slate-300 p-3.5 text-sm leading-relaxed text-slate-900 focus:border-[#0e7c7b] focus:outline-none"
                />
                <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      ref={fileInputRef}
                      id="upload-request-file"
                      name="uploadRequestFile"
                      type="file"
                      accept=".txt,.md,.csv,.log,.docx"
                      onChange={handleUploadFile}
                      className="sr-only"
                    />
                    <button
                      type="button"
                      disabled={uploadingFile || loading}
                      onClick={() => fileInputRef.current?.click()}
                      className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
                    >
                      <Upload className="h-3 w-3" />
                      {uploadingFile ? "Reading file..." : "Upload .txt / .md / .docx"}
                    </button>
                    {inputText && (
                      <button
                        type="button"
                        disabled={loading}
                        onClick={() => {
                          setInputText("");
                          setErrorMsg(null);
                        }}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-100"
                      >
                        <Eraser className="h-3 w-3" /> Clear
                      </button>
                    )}
                    <span className="hidden sm:inline">
                      No external integrations; API keys stay server-side.
                    </span>
                  </div>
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

              {loading && progressText && (
                <PipelineStepper
                  currentStep={progressStep}
                  stageLabel={progressText}
                />
              )}

              <div className="flex flex-wrap items-center justify-end gap-3 pt-1">

                <button
                  type="submit"
                  disabled={loading || !inputText.trim() || inputText.length > MAX_CHARS}
                  className="inline-flex items-center gap-2 rounded-xl bg-[#0e7c7b] px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-[#0a5f5e] disabled:opacity-50"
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
            <JourneyBar steps={steps} />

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
                Client’s message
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
                Review
              </button>
            </div>

            {analysis.notices && analysis.notices.length > 0 && (
              <div
                role="status"
                className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
              >
                <strong className="font-semibold">Reduced-quality mode: </strong>
                {analysis.notices.join(" ")}
              </div>
            )}
            {analysis.source === "cache" && (
              <div
                role="status"
                className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
              >
                Loaded instantly from a saved result of an identical request (no AI quota
                used). Your edits are private to this copy.
              </div>
            )}

            <div
              className="grid grid-cols-1 gap-6 lg:grid-cols-12"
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
                  locked={(analysis.replies?.length ?? 0) > 0}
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
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="w-full min-w-0 sm:w-auto sm:flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                          Project Scope
                        </span>
                        <span className="rounded-full bg-[#ddf3f1] px-2.5 py-0.5 text-[11px] font-medium text-[#0a5f5e] dark:bg-teal-950/60 dark:text-teal-200">
                          {Math.round(analysis.classification.confidence * 100)}% confidence
                        </span>
                        {analysis.classification.category_overridden && (
                          <span className="rounded-full bg-[#ede9fe] px-2 py-0.5 text-[11px] font-medium text-[#5b21b6]">
                            Overridden
                          </span>
                        )}
                      </div>
                      <p className="mt-1 break-words text-base font-semibold text-[#14213d] dark:text-slate-100">
                        {analysis.classification.project_type ||
                          analysis.classification.category}
                      </p>
                    </div>

                    <label htmlFor="override-category-select" className="flex min-w-0 max-w-full items-center gap-2 text-xs text-slate-600">
                      <span className="text-[11px] font-medium text-slate-500">Category</span>
                      <select
                        id="override-category-select"
                        name="overrideCategorySelect"
                        aria-label="Override project category"
                        disabled={loading}
                        value={analysis.classification.category}
                        onChange={(e) => handleCategoryOverride(e.target.value)}
                        className="h-8 min-w-0 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-900"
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

                  {readiness && <ReadinessCard view={readiness} onGo={goTab} />}
                </div>

                {/* Right-Pane Tabs */}
                <div
                  role="tablist"
                  aria-label="Review workspace sections"
                  className="grid grid-cols-2 gap-1 rounded-xl border border-[#e2dfd7] bg-[#e9e7df] p-1 sm:grid-cols-6 dark:border-slate-700 dark:bg-slate-800"
                >
                  {(
                    [
                      { id: "audit", label: `Findings (${analysis.findings.length})` },
                      { id: "brief", label: "Brief" },
                      {
                        id: "checklist",
                        label: `To-do (${analysis.deliverables.length})`,
                      },
                      {
                        id: "questions",
                        label: `Questions (${analysis.questions.filter((q) => q.included).length})`,
                      },
                      {
                        id: "replies",
                        label: `Replies (${analysis.replies?.length ?? 0})`,
                      },
                      { id: "handoff", label: "Build plan" },
                    ] as const
                  ).map((t, idx, allTabs) => (
                    <button
                      key={t.id}
                      id={`tab-${t.id}`}
                      ref={(el) => {
                        tabRefs.current[t.id] = el;
                      }}
                      role="tab"
                      data-tour-target={t.id === "questions" ? "questions-tab" : undefined}
                      aria-selected={activeTab === t.id}
                      aria-controls={`tabpanel-${t.id}`}
                      tabIndex={activeTab === t.id ? 0 : -1}
                      type="button"
                      onClick={() => setActiveTab(t.id)}
                      onKeyDown={(e) => {
                        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
                        e.preventDefault();
                        const nextIdx =
                          e.key === "ArrowRight"
                            ? (idx + 1) % allTabs.length
                            : (idx - 1 + allTabs.length) % allTabs.length;
                        const nextTab = allTabs[nextIdx].id;
                        setActiveTab(nextTab);
                        tabRefs.current[nextTab]?.focus();
                      }}
                      className={`relative h-8 rounded-lg px-3 text-xs font-semibold transition ${
                        activeTab === t.id
                          ? "bg-[#14213d] text-white shadow-sm dark:bg-slate-900"
                          : "text-slate-600 hover:bg-white/60 hover:text-[#14213d] dark:text-slate-300 dark:hover:text-white"
                      }`}
                      title={
                        t.id === "replies" && unreadReplies > 0
                          ? `${unreadReplies} new client repl${unreadReplies === 1 ? "y" : "ies"} - open one to read it`
                          : undefined
                      }
                    >
                      {t.label}
                      {t.id === "replies" && unreadReplies > 0 && (
                        <>
                          <span
                            aria-hidden="true"
                            className="absolute -right-1 -top-1.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-amber-400 px-1 text-[10px] font-bold leading-none text-[#14213d] ring-2 ring-[#e9e7df] dark:ring-slate-800"
                          >
                            {unreadReplies > 9 ? "9+" : unreadReplies}
                          </span>
                          <span className="sr-only">, {unreadReplies} new</span>
                        </>
                      )}
                    </button>
                  ))}
                </div>

                {activeTab === "audit" && (
                  <div
                    role="tabpanel"
                    id="tabpanel-audit"
                    aria-labelledby="tab-audit"
                  >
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
                      hiddenIds={hiddenIds}
                      onToast={showToast}
                      onDeferDelete={deferDelete}
                    />
                  </div>
                )}

                {activeTab === "brief" && (
                  <div
                    role="tabpanel"
                    id="tabpanel-brief"
                    aria-labelledby="tab-brief"
                  >
                    <BriefTab
                      analysis={analysis}
                      onSaveSection={handleSaveBriefSection}
                    />
                  </div>
                )}

                {activeTab === "checklist" && (
                  <div
                    role="tabpanel"
                    id="tabpanel-checklist"
                    aria-labelledby="tab-checklist"
                  >
                    <ChecklistTab
                      items={analysis.deliverables}
                      onUpdateDeliverables={handleUpdateDeliverables}
                      onToast={showToast}
                    />
                  </div>
                )}

                {activeTab === "questions" && (
                  <div
                    role="tabpanel"
                    id="tabpanel-questions"
                    aria-labelledby="tab-questions"
                  >
                    <QuestionsTab
                      questions={analysis.questions}
                      onUpdateQuestions={handleUpdateQuestions}
                      analysisId={analysis.id}
                      onRefresh={async () => setAnalysis(await getAnalysis(analysis.id))}
                      onNotify={showToast}
                      onOpenReplies={() => setActiveTab("replies")}
                    />
                  </div>
                )}

                {activeTab === "handoff" && (
                  <div role="tabpanel" id="tabpanel-handoff" aria-labelledby="tab-handoff">
                    <HandoffTab key={analysis.updated_at} analysisId={analysis.id} />
                  </div>
                )}

                {activeTab === "replies" && (
                  <div
                    role="tabpanel"
                    id="tabpanel-replies"
                    aria-labelledby="tab-replies"
                  >
                    <RepliesTab
                      analysis={analysis}
                      submitting={replySubmitting}
                      error={replyError}
                      onSubmit={handleAddReply}
                      onClearError={() => setReplyError(null)}
                      onCopied={showToast}
                      analysingPendingId={analysingPendingId}
                      pendingError={pendingReplyError}
                      onAnalysePending={handleAnalysePendingReply}
                      onClearPendingError={() => setPendingReplyError(null)}
                      readReplyIds={readReplyIds}
                      onReadPending={markReplyRead}
                    />
                  </div>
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

      <RecentBriefsDrawer
        open={showHistoryDrawer}
        activeAnalysisId={analysis?.id ?? null}
        onClose={() => setShowHistoryDrawer(false)}
        onSelectAnalysis={handleOpenSavedAnalysis}
        onDeletedActive={() => {
          setAnalysis(null);
          setActiveFindingId(null);
        }}
        onNotify={showToast}
      />

      {/* Delete Confirmation Modal */}
      {showDeleteConfirm && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-confirm-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <h2
              id="delete-confirm-title"
              className="text-base font-bold text-slate-900"
            >
              Permanently Delete Analysis?
            </h2>
            <p className="mt-2 text-xs leading-relaxed text-slate-600">
              This will permanently remove the stored client request, extracted
              findings, draft brief, deliverables, questions, and development
              diagram from the database. This action cannot be undone.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                ref={deleteCancelBtnRef}
                type="button"
                disabled={deletingData}
                onClick={() => setShowDeleteConfirm(false)}
                className="rounded-lg border border-slate-300 bg-white px-4 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={deletingData}
                onClick={() => void handleDeleteAnalysis()}
                className="rounded-lg bg-rose-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-50"
              >
                {deletingData ? "Deleting..." : "Delete Permanently"}
              </button>
            </div>
          </div>
        </div>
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
                Signed in, your briefs are saved to your account. As a guest, they stay
                available only in this tab and are deleted after a day without changes.
              </li>
              <li>
                Accounts store your username, name, email and date of birth (if given).
                Passwords are stored only as salted hashes.
              </li>
              <li>
                Nothing is sent to your client automatically. A client link shows them a
                reduced view, and you can turn it off at any time.
              </li>
              <li>
                Click <strong>Delete My Data</strong> at any time to permanently
                remove the stored request and analysis.
              </li>
            </ul>
            <div className="mt-4 flex justify-end">
              <button
                ref={privacyCloseBtnRef}
                type="button"
                onClick={() => setShowPrivacyModal(false)}
                className="rounded-lg bg-[#0e7c7b] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#0a5f5e]"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
      {/* Toast Feedback */}
      {tourStep !== null && analysis && (
        <QuickTour
          step={tourStep}
          onStep={setTourStep}
          onClose={() => {
            markTourDone();
            setTourStep(null);
          }}
        />
      )}
      {toast && (
        <div
          role="status"
          aria-live="polite"
          className={`fixed right-4 z-50 inline-flex max-w-[calc(100%-2rem)] items-center gap-3 rounded-xl border border-slate-200 bg-[#14213d] px-4 py-2.5 text-xs font-medium text-white shadow-lg ${
            tourStep !== null ? "bottom-44 sm:bottom-4" : "bottom-4"
          }`}
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
          <span className="min-w-0">{toast.msg}</span>
          {toast.undo && (
            <button
              type="button"
              onClick={runUndo}
              className="shrink-0 rounded-md px-2 py-1 font-semibold text-teal-200 underline-offset-2 hover:underline focus-visible:outline-white"
            >
              Undo
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export default App;