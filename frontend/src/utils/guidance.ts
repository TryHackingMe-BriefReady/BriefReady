import type { AnalysisResponse } from "../types";

export type TabId = "audit" | "brief" | "checklist" | "questions" | "replies" | "handoff";
export type StepState = "done" | "current" | "todo";

export interface JourneyStep {
  id: string;
  label: string;
  tab: TabId | null;
  state: StepState;
}

export interface ReadinessView {
  headline: string;
  why: string;
  tone: "ok" | "warn" | "stop";
  percent: number;
  done: number;
  total: number;
  next: { label: string; tab: TabId };
}

type Source = Pick<AnalysisResponse, "findings" | "replies" | "readiness">;

const open = (a: Source) =>
  a.findings.filter((f) => f.status !== "confirmed" && f.resolution.state === "open");

const hasReplies = (a: Source) =>
  (a.replies?.length ?? 0) > 0 || a.findings.some((f) => f.client_confirmed);

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

const STEPS: [string, string, TabId | null][] = [
  ["paste", "Paste", null],
  ["review", "Review", "audit"],
  ["ask", "Ask", "questions"],
  ["agree", "Agree", "replies"],
  ["handoff", "Build plan", "handoff"],
];

/** Where the person most likely is, worked out from the data and the tabs they have opened. */
export function journey(a: Source, visited: ReadonlySet<TabId>): JourneyStep[] {
  let current = 1;
  if (open(a).length === 0) current = 4;
  else if (hasReplies(a)) current = 3;
  else if (visited.has("questions")) current = 2;
  return STEPS.map(([id, label, tab], i) => ({
    id,
    label,
    tab,
    state: i < current ? "done" : i === current ? "current" : "todo",
  }));
}

export function readinessView(a: Source): ReadinessView {
  const items = open(a);
  const conflicts = items.filter((f) => f.status === "conflicting").length;
  const critical = items.filter(
    (f) => f.status !== "conflicting" && f.priority === "critical"
  ).length;
  const rest = items.length - conflicts - critical;

  const parts: string[] = [];
  if (conflicts) parts.push(plural(conflicts, "conflict to settle", "conflicts to settle"));
  if (critical) parts.push(plural(critical, "critical question to answer", "critical questions to answer"));
  if (rest) parts.push(plural(rest, "smaller item to check", "smaller items to check"));

  const live = a.findings.filter((f) => f.resolution.state !== "deferred");
  const done = live.filter((f) => f.status === "confirmed" || f.resolution.state === "resolved").length;
  const signal = a.readiness.ready_signal;

  return {
    headline:
      signal === "no_critical_blockers"
        ? "Ready to quote"
        : signal === "review_warnings"
        ? "Almost ready to quote"
        : "Not ready to quote yet",
    why: parts.length ? parts.join(" · ") : "Every finding is confirmed or answered.",
    tone: signal === "no_critical_blockers" ? "ok" : signal === "review_warnings" ? "warn" : "stop",
    percent: live.length ? Math.round((done / live.length) * 100) : 0,
    done,
    total: live.length,
    next:
      items.length === 0
        ? { label: "Open the build plan", tab: "handoff" }
        : hasReplies(a)
        ? { label: "Resolve what is left", tab: "audit" }
        : { label: "Send the questions", tab: "questions" },
  };
}