import { describe, expect, it } from "vitest";
import { buildTextSegments } from "../highlights";
import {
  buildDiffChips,
  buildReplySegments,
  formatDiffLine,
  groupAnswersByQuote,
  readinessDelta,
} from "../replyDiff";
import type {
  Finding,
  ReadinessSnapshot,
  ReplyAnswerMatch,
  ScopeDiffSummary,
} from "../../types";

const readiness = (label: string, critical: number): ReadinessSnapshot => ({
  status_label: label,
  ready_signal: "clarification_needed",
  confirmed_count: 1,
  open_critical_count: critical,
  open_conflict_count: 0,
  open_unclear_count: 0,
  open_missing_count: 0,
});

const summary = (over: Partial<ScopeDiffSummary> = {}): ScopeDiffSummary => ({
  added_count: 0,
  changed_count: 0,
  answered_count: 0,
  partial_count: 0,
  contradiction_count: 0,
  scope_growth_count: 0,
  open_questions_before: 10,
  open_questions_after: 7,
  readiness_before: readiness("Needs clarification (3 critical)", 3),
  readiness_after: readiness("Needs clarification (1 critical)", 1),
  ...over,
});

const answer = (
  id: string,
  start: number,
  end: number,
  status: ReplyAnswerMatch["status"] = "answered"
): ReplyAnswerMatch => ({
  question_id: id,
  question: `Question ${id}?`,
  dimension: "budget",
  priority: "critical",
  status,
  earlier_quotes: [],
  quote: { text: "The budget is $3000.", start, end, verified: true, version: 2 },
});

describe("scope diff summary", () => {
  it("shows the headline counts and hides zeros", () => {
    const s = summary({
      added_count: 2,
      answered_count: 3,
      contradiction_count: 1,
      scope_growth_count: 2,
    });
    expect(formatDiffLine(s)).toBe(
      "+2 new requirements added \u00b7 3 open questions answered \u00b7 1 new contradiction introduced"
    );
    expect(buildDiffChips(s).map((c) => c.key)).toEqual([
      "added",
      "answered",
      "contradiction",
    ]);
  });

  it("uses singular wording and flags scope growth", () => {
    const chips = buildDiffChips(
      summary({ added_count: 1, scope_growth_count: 1, changed_count: 1 })
    );
    expect(chips.find((c) => c.key === "added")?.label).toBe("+1 new requirement added");
    expect(chips.find((c) => c.key === "added")?.tone).toBe("warn");
    expect(chips.find((c) => c.key === "changed")?.label).toBe("1 value changed");
  });

  it("says so when nothing changed", () => {
    expect(formatDiffLine(summary())).toBe("No change to the agreed scope detected");
  });

  it("reports the readiness movement", () => {
    const d = readinessDelta(
      readiness("before", 3),
      readiness("after", 1)
    );
    expect(d.changed).toBe(true);
    expect(d.criticalDelta).toBe(-2);
  });
});

describe("answer grouping", () => {
  it("lists one sentence once even when it answers several questions", () => {
    const groups = groupAnswersByQuote(
      [answer("a", 10, 30), answer("b", 10, 30), answer("c", 40, 60), answer("d", 70, 80, "partial")],
      "answered"
    );
    expect(groups).toHaveLength(2);
    expect(groups[0].answers.map((a) => a.question_id)).toEqual(["a", "b"]);
    expect(groupAnswersByQuote([answer("d", 70, 80, "partial")], "partial")).toHaveLength(1);
  });
});

describe("reply highlighting", () => {
  it("covers the whole reply and marks the answered span", () => {
    const text = "Hello. The budget is $3000. Bye.";
    const start = text.indexOf("The budget");
    const end = start + "The budget is $3000.".length;
    const segs = buildReplySegments(text, [answer("a", start, end)], [], []);
    expect(segs.map((s) => s.text).join("")).toBe(text);
    const hit = segs.find((s) => s.kind === "answer");
    expect(hit?.text).toBe("The budget is $3000.");
  });
});

describe("version-aware highlights", () => {
  it("never highlights the original text with quotes that belong to a reply", () => {
    const original = "A simple one-page website for our bakery.";
    const findings: Finding[] = [
      {
        id: "f1",
        dimension: "pages_screens",
        area: "Scope",
        status: "conflicting",
        statement: "Reply conflicts with the original",
        quotes: [
          { text: "simple one-page website", start: 2, end: 25, verified: true, version: 1 },
          // Offsets 0-10 point into the REPLY text; they must be ignored here.
          { text: "We need login", start: 0, end: 10, verified: true, version: 2 },
        ],
        resolution: { state: "open" },
        edited_by_user: false,
        origin_version: 2,
      },
    ];
    const segs = buildTextSegments(original, findings);
    const highlighted = segs.filter((s) => s.dominantStatus !== null);
    expect(highlighted).toHaveLength(1);
    expect(highlighted[0].text).toBe("simple one-page website");
  });
});
