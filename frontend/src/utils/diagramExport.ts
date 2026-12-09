import type { DevFlowGraph, DevFlowNode, DevFlowStatus } from "../types";

export const CARD_WIDTH = 268;
export const CARD_HEIGHT = 152;

export function computePortEndpoints(src: DevFlowNode, dst: DevFlowNode) {
  const sx = src.x + CARD_WIDTH / 2;
  const sy = src.y + CARD_HEIGHT / 2;
  const dx = dst.x + CARD_WIDTH / 2;
  const dy = dst.y + CARD_HEIGHT / 2;
  const vx = dx - sx;
  const vy = dy - sy;

  let x1: number;
  let y1: number;
  let x2: number;
  let y2: number;
  let cx1: number;
  let cy1: number;
  let cx2: number;
  let cy2: number;

  if (Math.abs(vx) >= Math.abs(vy)) {
    const dir = vx >= 0 ? 1 : -1;
    x1 = dir > 0 ? src.x + CARD_WIDTH : src.x;
    y1 = sy;
    x2 = dir > 0 ? dst.x : dst.x + CARD_WIDTH;
    y2 = dy;
    const offset = Math.max(48, Math.abs(x2 - x1) * 0.45);
    cx1 = x1 + dir * offset;
    cy1 = y1;
    cx2 = x2 - dir * offset;
    cy2 = y2;
  } else {
    const dir = vy >= 0 ? 1 : -1;
    x1 = sx;
    y1 = dir > 0 ? src.y + CARD_HEIGHT : src.y;
    x2 = dx;
    y2 = dir > 0 ? dst.y : dst.y + CARD_HEIGHT;
    const offset = Math.max(44, Math.abs(y2 - y1) * 0.45);
    cx1 = x1;
    cy1 = y1 + dir * offset;
    cx2 = x2;
    cy2 = y2 - dir * offset;
  }

  const midX = 0.125 * x1 + 0.375 * cx1 + 0.375 * cx2 + 0.125 * x2;
  const midY = 0.125 * y1 + 0.375 * cy1 + 0.375 * cy2 + 0.125 * y2;

  return { x1, y1, x2, y2, cx1, cy1, cx2, cy2, midX, midY };
}

function escapeXml(str: string): string {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

function wrapLines(text: string, maxChars: number, maxLines: number): string[] {
  const rawParagraphs = text.split("\n");
  const out: string[] = [];
  for (const para of rawParagraphs) {
    const words = para.split(/\s+/).filter(Boolean);
    let current = "";
    for (const w of words) {
      if ((current + " " + w).trim().length <= maxChars) {
        current = (current + " " + w).trim();
      } else {
        if (current) out.push(current);
        current = w;
        if (out.length >= maxLines) break;
      }
    }
    if (current && out.length < maxLines) out.push(current);
    if (out.length >= maxLines) break;
  }
  return out.slice(0, maxLines);
}

const SVG_COLORS: Record<
  DevFlowStatus,
  { stroke: string; bar: string; badgeBg: string; badgeFg: string; label: string; dash: string }
> = {
  confirmed: {
    stroke: "#10b981",
    bar: "#10b981",
    badgeBg: "#ecfdf5",
    badgeFg: "#065f46",
    label: "Confirmed",
    dash: "",
  },
  tbc: {
    stroke: "#f59e0b",
    bar: "#f59e0b",
    badgeBg: "#fffbeb",
    badgeFg: "#78350f",
    label: "To be confirmed",
    dash: "6,4",
  },
  user_added: {
    stroke: "#6366f1",
    bar: "#6366f1",
    badgeBg: "#eef2ff",
    badgeFg: "#3730a3",
    label: "Custom block",
    dash: "",
  },
};

export function buildDiagramSvgString(graph: DevFlowGraph): string {
  let minX = 0;
  let minY = 0;
  let maxX = 1120;
  let maxY = 620;

  if (graph.nodes.length > 0) {
    minX = Math.max(0, Math.min(...graph.nodes.map((n) => n.x)) - 48);
    minY = Math.max(0, Math.min(...graph.nodes.map((n) => n.y)) - 48);
    maxX = Math.max(...graph.nodes.map((n) => n.x + CARD_WIDTH)) + 64;
    maxY = Math.max(...graph.nodes.map((n) => n.y + CARD_HEIGHT)) + 64;
  }

  const width = Math.max(640, Math.round(maxX - minX));
  const height = Math.max(420, Math.round(maxY - minY));
  const byId = new Map(graph.nodes.map((n) => [n.id, n]));

  const parts: string[] = [
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="${minX} ${minY} ${width} ${height}">`,
    `<defs>`,
    `<pattern id="dots" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#cbd5e1"/></pattern>`,
    `<marker id="arrow-solid" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/></marker>`,
    `<marker id="arrow-tbc" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#d97706"/></marker>`,
    `</defs>`,
    `<rect x="${minX}" y="${minY}" width="${width}" height="${height}" fill="#f8fafc"/>`,
    `<rect x="${minX}" y="${minY}" width="${width}" height="${height}" fill="url(#dots)"/>`,
  ];

  // Edges
  for (const edge of graph.edges) {
    const src = byId.get(edge.source);
    const dst = byId.get(edge.target);
    if (!src || !dst) continue;
    const { x1, y1, x2, y2, cx1, cy1, cx2, cy2, midX, midY } = computePortEndpoints(
      src,
      dst
    );
    const isTbc = dst.status === "tbc";
    const color = isTbc ? "#d97706" : "#334155";
    const dash = isTbc ? ` stroke-dasharray="6 4"` : "";
    const marker = isTbc ? "url(#arrow-tbc)" : "url(#arrow-solid)";
    parts.push(
      `<circle cx="${x1}" cy="${y1}" r="3.5" fill="${color}"/>`,
      `<path d="M ${x1} ${y1} C ${cx1} ${cy1}, ${cx2} ${cy2}, ${x2} ${y2}" fill="none" stroke="${color}" stroke-width="2.2"${dash} marker-end="${marker}"/>`
    );
    if (edge.label) {
      const labelW = Math.max(48, edge.label.length * 6.2 + 16);
      parts.push(
        `<rect x="${midX - labelW / 2}" y="${midY - 11}" width="${labelW}" height="22" rx="11" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>`,
        `<text x="${midX}" y="${midY + 3.5}" text-anchor="middle" font-family="Inter, Arial, sans-serif" font-size="10.5" font-weight="600" fill="#334155">${escapeXml(edge.label)}</text>`
      );
    }
  }

  // Nodes
  for (const node of graph.nodes) {
    const c = SVG_COLORS[node.status];
    const dashAttr = c.dash ? ` stroke-dasharray="${c.dash}"` : "";
    parts.push(
      `<rect x="${node.x}" y="${node.y}" width="${CARD_WIDTH}" height="${CARD_HEIGHT}" rx="14" fill="#ffffff" stroke="${c.stroke}" stroke-width="2"${dashAttr}/>`,
      `<rect x="${node.x + 1}" y="${node.y + 1}" width="${CARD_WIDTH - 2}" height="7" rx="4" fill="${c.bar}"/>`,
      `<text x="${node.x + 14}" y="${node.y + 26}" font-family="Inter, Arial, sans-serif" font-size="10" font-weight="700" fill="#64748b">${escapeXml(node.actor.toUpperCase())}</text>`,
      `<rect x="${node.x + 14}" y="${node.y + 34}" width="104" height="18" rx="9" fill="${c.badgeBg}"/>`,
      `<text x="${node.x + 66}" y="${node.y + 46.5}" text-anchor="middle" font-family="Inter, Arial, sans-serif" font-size="9.5" font-weight="700" fill="${c.badgeFg}">${escapeXml(c.label)}</text>`,
      `<text x="${node.x + CARD_WIDTH - 14}" y="${node.y + 46.5}" text-anchor="end" font-family="Inter, Arial, sans-serif" font-size="9.5" font-weight="600" fill="#94a3b8">${escapeXml(node.kind.toUpperCase())}</text>`,
      `<text x="${node.x + 14}" y="${node.y + 70}" font-family="Inter, Arial, sans-serif" font-size="12" font-weight="700" fill="#0f172a">${escapeXml(node.title.slice(0, 34))}</text>`
    );

    const lines = wrapLines(node.description || "", 40, 4);
    lines.forEach((ln, idx) => {
      parts.push(
        `<text x="${node.x + 14}" y="${node.y + 89 + idx * 14}" font-family="Inter, Arial, sans-serif" font-size="10.5" fill="#475569">${escapeXml(ln)}</text>`
      );
    });
  }

  parts.push("</svg>");
  return parts.join("");
}

export function downloadDiagramSvg(graph: DevFlowGraph, filename = "briefready-dev-diagram.svg"): void {
  const svg = buildDiagramSvgString(graph);
  const blob = new Blob([svg], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export async function renderDiagramPngDataUrl(graph: DevFlowGraph): Promise<string> {
  const svgStr = buildDiagramSvgString(graph);
  const svgBlob = new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(svgBlob);

  try {
    const img = new Image();
    await new Promise<void>((resolve, reject) => {
      img.onload = () => resolve();
      img.onerror = () => reject(new Error("Failed to render diagram image."));
      img.src = url;
    });

    const scale = 2;
    const canvas = document.createElement("canvas");
    canvas.width = img.width * scale;
    canvas.height = img.height * scale;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Canvas context unavailable.");
    ctx.scale(scale, scale);
    ctx.drawImage(img, 0, 0);

    return canvas.toDataURL("image/png");
  } finally {
    URL.revokeObjectURL(url);
  }
}

export async function downloadDiagramPng(
  graph: DevFlowGraph,
  filename = "briefready-dev-diagram.png"
): Promise<void> {
  const dataUrl = await renderDiagramPngDataUrl(graph);
  const a = document.createElement("a");
  a.href = dataUrl;
  a.download = filename;
  a.click();
}
