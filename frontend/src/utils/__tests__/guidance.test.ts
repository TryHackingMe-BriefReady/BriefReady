import { describe, expect, it } from "vitest";
import { journey, readinessView, type TabId } from "../guidance";

const f = (status: string, state = "open", priority = "important", extra = {}) =>
  ({ status, priority, resolution: { state }, ...extra }) as never;
const base = (findings: unknown[], signal = "clarification_needed", replies: unknown[] = []) =>
  ({ findings, replies, readiness: { ready_signal: signal } }) as never;

describe("readinessView", () => {
  it("explains what blocks a quote and what to do next", () => {
    const v = readinessView(
      base([f("conflicting", "open", "critical"), f("missing", "open", "critical"), f("unclear"), f("confirmed")])
    );
    expect(v.headline).toBe("Not ready to quote yet");
    expect(v.why).toBe("1 conflict to settle · 1 critical question to answer · 1 smaller item to check");
    expect(v.next).toEqual({ label: "Send the questions", tab: "questions" });
    expect(v.percent).toBe(25);
  });

  it("is ready when nothing is open", () => {
    const v = readinessView(base([f("confirmed"), f("unclear", "resolved")], "no_critical_blockers"));
    expect(v.tone).toBe("ok");
    expect(v.next.tab).toBe("handoff");
    expect(v.percent).toBe(100);
  });

  it("ignores deferred items and handles an empty list", () => {
    expect(readinessView(base([f("unclear", "deferred")])).percent).toBe(0);
  });
});

describe("journey", () => {
  const current = (a: never, visited: TabId[] = []) =>
    journey(a, new Set(visited)).find((s) => s.state === "current")?.id;

  it("moves from review to ask to agree to build plan", () => {
    const open = [f("unclear")];
    expect(current(base(open))).toBe("review");
    expect(current(base(open), ["questions"])).toBe("ask");
    expect(current(base(open, "x", [{}]))).toBe("agree");
    expect(current(base([f("confirmed")]))).toBe("handoff");
  });

  it("marks earlier steps as done", () => {
    const steps = journey(base([f("confirmed")]), new Set());
    expect(steps.map((s) => s.state)).toEqual(["done", "done", "done", "done", "current"]);
  });
});