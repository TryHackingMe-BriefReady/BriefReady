import type {
  AnalysisResponse,
  BriefSections,
  DeliverableItem,
  DevFlowGraph,
  QuestionItem,
} from "../types";

export const BRIEF_SECTION_ORDER: Array<keyof BriefSections> = [
  "overview",
  "objective",
  "users_roles",
  "confirmed_requirements",
  "unclear_items",
  "missing_decisions",
  "developer_confirmed_answers",
  "deliverables",
  "timeline",
  "budget",
  "definition_of_done",
  "out_of_scope_deferred",
];

export function formatBriefMarkdown(analysis: AnalysisResponse): string {
  const lines: string[] = [
    `# Project Brief Draft (${analysis.classification.category.replace(/_/g, " ")})`,
    "",
    "> AI-assisted draft — needs client approval. Unresolved fields are marked To be confirmed.",
    "",
  ];
  for (const key of BRIEF_SECTION_ORDER) {
    const sec = analysis.brief[key];
    lines.push(`## ${sec.title}`);
    lines.push(sec.content || "To be confirmed");
    lines.push("");
  }
  return lines.join("\n").trim();
}

export function formatBriefPlainText(analysis: AnalysisResponse): string {
  const lines: string[] = [
    `PROJECT BRIEF DRAFT (${analysis.classification.category.replace(/_/g, " ").toUpperCase()})`,
    "Note: AI-assisted draft — needs client approval.",
    "",
  ];
  for (const key of BRIEF_SECTION_ORDER) {
    const sec = analysis.brief[key];
    lines.push(`${sec.title.toUpperCase()}`);
    lines.push(sec.content || "To be confirmed");
    lines.push("");
  }
  return lines.join("\n").trim();
}

export function formatChecklistMarkdown(items: DeliverableItem[]): string {
  if (items.length === 0) {
    return "- [ ] To be confirmed (no confirmed deliverables yet)";
  }
  return items
    .map((d) => {
      const box = d.checked ? "[x]" : "[ ]";
      const suffix = d.pending_note ? ` _(Pending: ${d.pending_note})_` : "";
      return `- ${box} ${d.text}${suffix}`;
    })
    .join("\n");
}

export function formatQuestionsForCopy(
  questions: QuestionItem[],
  mode: "client" | "internal"
): string {
  const selected = questions.filter((q) => q.included);
  if (selected.length === 0) {
    return "No questions currently selected.";
  }

  if (mode === "client") {
    const lines: string[] = [
      "Hi! Thanks for sharing the project details. Before finalizing the estimate and plan, could you clarify a few quick points?",
      "",
    ];
    selected.forEach((q, idx) => {
      lines.push(`${idx + 1}. ${q.question}`);
    });
    lines.push("");
    lines.push("Once you confirm these, I can share an accurate timeline and scope.");
    return lines.join("\n");
  }

  const lines: string[] = ["INTERNAL SCOPING QUESTIONS", ""];
  selected.forEach((q, idx) => {
    const quotePart =
      q.quotes.length > 0 ? ` | Quotes: ${q.quotes.map((t) => `"${t}"`).join(", ")}` : "";
    const baselinePart = q.from_baseline ? " | [Category baseline]" : "";
    lines.push(
      `${idx + 1}. [${q.priority.toUpperCase()}] [${q.area} / ${q.dimension}] ${q.question}${quotePart}${baselinePart}`
    );
  });
  return lines.join("\n");
}

export function formatDevFlowMermaid(graph: DevFlowGraph): string {
  const actorAlias = (actor: string): string => {
    if (actor === "Client") return "Client";
    if (actor === "Developer") return "Dev";
    if (actor === "System / QA") return "QA";
    return "Team";
  };

  const lines: string[] = [
    "sequenceDiagram",
    "    participant Client as Client",
    "    participant Team as Client & Dev",
    "    participant Dev as Developer",
    "    participant QA as System / QA",
  ];

  const byId = new Map(graph.nodes.map((n) => [n.id, n]));
  const sortedNodes = [...graph.nodes].sort((a, b) => a.y - b.y || a.x - b.x);

  if (graph.edges.length === 0) {
    for (const node of sortedNodes) {
      const p = actorAlias(node.actor);
      const tag = node.status === "tbc" ? " [TBC]" : "";
      lines.push(`    Note over ${p}: ${node.title.replace(/[:\n]/g, " ")}${tag}`);
    }
    return lines.join("\n");
  }

  for (const edge of graph.edges) {
    const src = byId.get(edge.source);
    const dst = byId.get(edge.target);
    if (!src || !dst) continue;
    const fromP = actorAlias(src.actor);
    const toP = actorAlias(dst.actor);
    const tbcMark = dst.status === "tbc" ? " (TBC)" : "";
    const msg = `${dst.title}${edge.label ? ` — ${edge.label}` : ""}${tbcMark}`.replace(
      /[:\n]/g,
      " "
    );
    const arrow = dst.status === "tbc" ? "-->>" : "->>";
    lines.push(`    ${fromP}${arrow}${toP}: ${msg}`);
  }

  return lines.join("\n");
}
