import { describe, expect, it } from "vitest";
import { buildTextSegments } from "../highlights";
import {
  formatChecklistMarkdown,
  formatDevFlowMermaid,
  formatQuestionsForCopy,
} from "../formatters";
import { buildDiagramSvgString } from "../diagramExport";
import type { Finding } from "../../types";

describe("buildTextSegments", () => {
  it("handles overlapping confirmed and conflicting spans", () => {
    const text = "Order custom cakes online and pay via card.";
    const findings: Finding[] = [
      {
        id: "f1",
        dimension: "features",
        area: "Scope",
        status: "confirmed",
        statement: "Online ordering",
        quotes: [{ text: "Order custom cakes online", start: 0, end: 25, verified: true }],
        resolution: { state: "open" },
        edited_by_user: false,
      },
      {
        id: "f2",
        dimension: "payments",
        area: "Tech & Security",
        status: "conflicting",
        statement: "Card conflict",
        quotes: [{ text: "cakes online and pay via card", start: 13, end: 42, verified: true }],
        resolution: { state: "open" },
        edited_by_user: false,
      },
    ];

    const segs = buildTextSegments(text, findings);
    expect(segs.map((s) => s.text).join("")).toBe(text);
    const overlap = segs.find((s) => s.start === 13 && s.end === 25);
    expect(overlap?.spans).toHaveLength(2);
    expect(overlap?.dominantStatus).toBe("conflicting");
  });
});

describe("formatters", () => {
  it("formats checklist and client/internal questions cleanly", () => {
    const md = formatChecklistMarkdown([
      { id: "1", text: "Product catalog", origin: "confirmed_quote", checked: false },
    ]);
    expect(md).toBe("- [ ] Product catalog");

    const clientMsg = formatQuestionsForCopy(
      [
        {
          id: "q1",
          priority: "critical",
          dimension: "budget",
          area: "Budget & Timeline",
          question: "What is your budget range?",
          quotes: ["flexible budget"],
          included: true,
          from_baseline: false,
        },
      ],
      "client"
    );
    expect(clientMsg).toContain("1. What is your budget range?");
    expect(clientMsg).not.toContain("Budget & Timeline");

    const internalMsg = formatQuestionsForCopy(
      [
        {
          id: "q1",
          priority: "critical",
          dimension: "budget",
          area: "Budget & Timeline",
          question: "What is your budget range?",
          quotes: ["flexible budget"],
          included: true,
          from_baseline: false,
        },
      ],
      "internal"
    );
    expect(internalMsg).toContain("[CRITICAL]");
    expect(internalMsg).toContain("flexible budget");

    const mermaid = formatDevFlowMermaid({
      nodes: [
        {
          id: "n1",
          title: "Clarify Budget",
          description: "Ask budget",
          actor: "Client & Developer",
          kind: "clarify",
          status: "tbc",
          x: 0,
          y: 0,
          source_finding_ids: [],
          edited_by_user: false,
        },
        {
          id: "n2",
          title: "Build Store",
          description: "Implement catalog",
          actor: "Developer",
          kind: "build",
          status: "confirmed",
          x: 300,
          y: 0,
          source_finding_ids: [],
          edited_by_user: false,
        },
      ],
      edges: [{ id: "e1", source: "n1", target: "n2", label: "Approved" }],
    });
    expect(mermaid).toContain("sequenceDiagram");
    expect(mermaid).toContain("Build Store — Approved");

    const svg = buildDiagramSvgString({
      nodes: [
        {
          id: "n1",
          title: "Clarify Budget",
          description: "Ask budget",
          actor: "Client & Developer",
          kind: "clarify",
          status: "tbc",
          x: 84,
          y: 40,
          source_finding_ids: [],
          edited_by_user: false,
        },
        {
          id: "n2",
          title: "Build Store",
          description: "Implement catalog",
          actor: "Developer",
          kind: "build",
          status: "confirmed",
          x: 464,
          y: 40,
          source_finding_ids: [],
          edited_by_user: false,
        },
      ],
      edges: [{ id: "e1", source: "n1", target: "n2", label: "Approved" }],
    });
    expect(svg).toContain("<svg");
    expect(svg).toContain("Clarify Budget");
    expect(svg).toContain("Build Store");
  });
});
