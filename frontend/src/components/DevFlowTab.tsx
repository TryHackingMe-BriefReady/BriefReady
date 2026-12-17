import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowRight,
  Check,
  ChevronDown,
  Code2,
  Copy,
  Download,
  FileCode2,
  FileDown,
  Image as ImageIcon,
  LayoutTemplate,
  Minus,
  MousePointer2,
  Pencil,
  Plus,
  RefreshCw,
  Square,
  Trash2,
} from "lucide-react";
import { downloadDiagramAsPdf } from "../api";
import type {
  DevFlowActor,
  DevFlowEdge,
  DevFlowGraph,
  DevFlowKind,
  DevFlowNode,
  DevFlowStatus,
} from "../types";
import {
  CARD_HEIGHT,
  CARD_WIDTH,
  computePortEndpoints,
  downloadDiagramPng,
  downloadDiagramSvg,
  renderDiagramPngDataUrl,
} from "../utils/diagramExport";
import { formatDevFlowMermaid } from "../utils/formatters";

interface DevFlowTabProps {
  analysisId: string;
  category: string;
  graph: DevFlowGraph;
  onSaveGraph: (next: DevFlowGraph) => Promise<void>;
  onRegenerateFromBrief?: () => Promise<void>;
}

type CanvasTool = "select" | "add_block" | "arrow";

const STATUS_STYLE: Record<
  DevFlowStatus,
  { border: string; topBar: string; badge: string; label: string }
> = {
  confirmed: {
    border: "border-2 border-emerald-500 bg-white",
    topBar: "bg-emerald-500",
    badge: "bg-emerald-50 text-emerald-800 border border-emerald-200",
    label: "Confirmed",
  },
  tbc: {
    border: "border-2 border-dashed border-amber-500 bg-white",
    topBar: "bg-amber-500",
    badge: "bg-amber-50 text-amber-900 border border-amber-200",
    label: "To be confirmed",
  },
  user_added: {
    border: "border-2 border-indigo-500 bg-white",
    topBar: "bg-indigo-500",
    badge: "bg-indigo-50 text-indigo-800 border border-indigo-200",
    label: "Custom block",
  },
};

export const DevFlowTab: React.FC<DevFlowTabProps> = ({
  analysisId,
  category,
  graph,
  onSaveGraph,
  onRegenerateFromBrief,
}) => {
  const [localGraph, setLocalGraph] = useState<DevFlowGraph>(graph);
  const [activeTool, setActiveTool] = useState<CanvasTool>("select");
  const [editingNodeId, setEditingNodeId] = useState<string | null>(null);
  const [connectSourceId, setConnectSourceId] = useState<string | null>(null);
  const [editingEdgeId, setEditingEdgeId] = useState<string | null>(null);
  const [edgeLabelDraft, setEdgeLabelDraft] = useState("");
  const [showMermaidCode, setShowMermaidCode] = useState(false);
  const [copiedMermaid, setCopiedMermaid] = useState(false);
  const [downloadMenuOpen, setDownloadMenuOpen] = useState(false);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [zoom, setZoom] = useState(0.9);
  const [saving, setSaving] = useState(false);

  const downloadMenuRef = useRef<HTMLDivElement | null>(null);
  const draggingRef = useRef<{
    id: string;
    startX: number;
    startY: number;
    origX: number;
    origY: number;
    moved: boolean;
  } | null>(null);
  const localGraphRef = useRef<DevFlowGraph>(graph);
  const zoomRef = useRef<number>(0.9);
  localGraphRef.current = localGraph;
  zoomRef.current = zoom;

  useEffect(() => {
    setLocalGraph(graph);
  }, [graph]);

  useEffect(() => {
    const onOutsideClick = (e: MouseEvent) => {
      if (
        downloadMenuRef.current &&
        !downloadMenuRef.current.contains(e.target as Node)
      ) {
        setDownloadMenuOpen(false);
      }
    };
    window.addEventListener("mousedown", onOutsideClick);
    return () => window.removeEventListener("mousedown", onOutsideClick);
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.key.toLowerCase() === "v") {
        setActiveTool("select");
        setConnectSourceId(null);
      } else if (e.key.toLowerCase() === "r") {
        setActiveTool("add_block");
        setConnectSourceId(null);
      } else if (e.key.toLowerCase() === "a") {
        setActiveTool("arrow");
        setConnectSourceId(null);
      } else if (e.key === "Escape") {
        setActiveTool("select");
        setConnectSourceId(null);
        setEditingEdgeId(null);
        setDownloadMenuOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const canvasDims = useMemo(() => {
    let maxX = 1160;
    let maxY = 660;
    for (const n of localGraph.nodes) {
      maxX = Math.max(maxX, n.x + CARD_WIDTH + 96);
      maxY = Math.max(maxY, n.y + CARD_HEIGHT + 96);
    }
    return { width: maxX, height: maxY };
  }, [localGraph.nodes]);

  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      const drag = draggingRef.current;
      if (!drag) return;
      const dx = (e.clientX - drag.startX) / zoomRef.current;
      const dy = (e.clientY - drag.startY) / zoomRef.current;
      if (Math.abs(dx) > 2 || Math.abs(dy) > 2) {
        drag.moved = true;
      }
      const nx = Math.max(76, Math.round((drag.origX + dx) / 8) * 8);
      const ny = Math.max(16, Math.round((drag.origY + dy) / 8) * 8);
      setLocalGraph((prev) => ({
        ...prev,
        nodes: prev.nodes.map((n) =>
          n.id === drag.id ? { ...n, x: nx, y: ny, edited_by_user: true } : n
        ),
      }));
    };

    const onUp = () => {
      const drag = draggingRef.current;
      if (!drag) return;
      draggingRef.current = null;
      if (drag.moved) {
        void onSaveGraph(localGraphRef.current);
      }
    };

    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    return () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    };
  }, [onSaveGraph]);

  const commitGraph = async (next: DevFlowGraph) => {
    setLocalGraph(next);
    setSaving(true);
    try {
      await onSaveGraph(next);
    } finally {
      setSaving(false);
    }
  };

  const createBlockAt = async (x: number, y: number) => {
    const count = localGraph.nodes.length;
    const newId = `node_${Date.now()}`;
    const newNode: DevFlowNode = {
      id: newId,
      title: `Step ${count + 1}: New Block`,
      description: "• Describe task scope, owner, or acceptance check.",
      actor: "Developer",
      kind: "build",
      status: "user_added",
      x: Math.max(84, x),
      y: Math.max(24, y),
      source_finding_ids: [],
      edited_by_user: true,
    };
    await commitGraph({
      nodes: [...localGraph.nodes, newNode],
      edges: localGraph.edges,
    });
    setActiveTool("select");
    setEditingNodeId(newId);
  };

  const handleCanvasClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (activeTool !== "add_block") return;
    if ((e.target as HTMLElement).closest("[data-flow-card='true']")) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const clickX = Math.round((e.clientX - rect.left) / zoom - CARD_WIDTH / 2);
    const clickY = Math.round((e.clientY - rect.top) / zoom - 40);
    void createBlockAt(clickX, clickY);
  };

  const handleCardPointerDown = (e: React.PointerEvent, node: DevFlowNode) => {
    if ((e.target as HTMLElement).closest("button, input, textarea, select")) {
      return;
    }
    if (activeTool !== "select" || editingNodeId === node.id) return;
    e.preventDefault();
    draggingRef.current = {
      id: node.id,
      startX: e.clientX,
      startY: e.clientY,
      origX: node.x,
      origY: node.y,
      moved: false,
    };
  };

  const handleCardClick = async (node: DevFlowNode) => {
    if (activeTool !== "arrow") return;
    if (!connectSourceId) {
      setConnectSourceId(node.id);
      return;
    }
    if (connectSourceId === node.id) {
      setConnectSourceId(null);
      return;
    }
    const exists = localGraph.edges.some(
      (e) => e.source === connectSourceId && e.target === node.id
    );
    if (!exists) {
      const nextEdge: DevFlowEdge = {
        id: `edge_${Date.now()}`,
        source: connectSourceId,
        target: node.id,
        label: "Next step",
      };
      await commitGraph({
        ...localGraph,
        edges: [...localGraph.edges, nextEdge],
      });
    }
    setConnectSourceId(null);
    setActiveTool("select");
  };

  const handleDeleteNode = async (id: string) => {
    const next: DevFlowGraph = {
      nodes: localGraph.nodes.filter((n) => n.id !== id),
      edges: localGraph.edges.filter((e) => e.source !== id && e.target !== id),
    };
    if (editingNodeId === id) setEditingNodeId(null);
    if (connectSourceId === id) setConnectSourceId(null);
    await commitGraph(next);
  };

  const handleAutoArrange = async () => {
    const colX = [84, 464, 844];
    const arranged = localGraph.nodes.map((n, idx) => {
      const row = Math.floor(idx / 3);
      const pos = idx % 3;
      const col = row % 2 === 0 ? pos : 2 - pos;
      return {
        ...n,
        x: colX[col],
        y: 40 + row * 236,
      };
    });
    await commitGraph({ ...localGraph, nodes: arranged });
  };

  const handleDownloadDiagramPdf = async () => {
    setExportingPdf(true);
    setDownloadMenuOpen(false);
    try {
      const pngDataUrl = await renderDiagramPngDataUrl(localGraph);
      const blob = await downloadDiagramAsPdf(analysisId, pngDataUrl);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `briefready-${category}-dev-diagram.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setExportingPdf(false);
    }
  };

  const handleCopyMermaid = async () => {
    await navigator.clipboard.writeText(formatDevFlowMermaid(localGraph));
    setCopiedMermaid(true);
    window.setTimeout(() => setCopiedMermaid(false), 2000);
  };

  const nodeById = useMemo(
    () => new Map(localGraph.nodes.map((n) => [n.id, n])),
    [localGraph.nodes]
  );

  return (
    <div className="flex h-full flex-col gap-2.5">
      {/* Uncrowded Single-Row Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 shadow-sm">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void handleAutoArrange()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <LayoutTemplate className="h-3.5 w-3.5" /> Auto-Arrange
          </button>

          {onRegenerateFromBrief && (
            <button
              type="button"
              onClick={() => void onRegenerateFromBrief()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
              title="Rebuild diagram from latest confirmed/TBC findings"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Sync from Brief
            </button>
          )}

          <span className="hidden rounded-md bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600 xl:inline-block">
            {activeTool === "select" && "Select: drag blocks or edit"}
            {activeTool === "add_block" && "Add Block: click canvas to place"}
            {activeTool === "arrow" &&
              (connectSourceId ? "Arrow: click target block" : "Arrow: click source block")}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {/* Zoom Controls */}
          <div className="inline-flex items-center rounded-lg border border-slate-200 bg-slate-50 px-1 py-0.5 text-xs">
            <button
              type="button"
              onClick={() => setZoom((z) => Math.max(0.65, Number((z - 0.1).toFixed(2))))}
              className="rounded p-1 text-slate-600 hover:bg-white"
              title="Zoom out"
            >
              <Minus className="h-3.5 w-3.5" />
            </button>
            <span className="w-10 text-center font-medium text-slate-700">
              {Math.round(zoom * 100)}%
            </span>
            <button
              type="button"
              onClick={() => setZoom((z) => Math.min(1.25, Number((z + 0.1).toFixed(2))))}
              className="rounded p-1 text-slate-600 hover:bg-white"
              title="Zoom in"
            >
              <Plus className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* Single Download Dropdown (Image PNG, PDF, SVG) */}
          <div className="relative" ref={downloadMenuRef}>
            <button
              type="button"
              disabled={exportingPdf}
              onClick={() => setDownloadMenuOpen((v) => !v)}
              aria-haspopup="menu"
              aria-expanded={downloadMenuOpen}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#0e7c7b] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#0a5f5e] disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" />
              <span>{exportingPdf ? "Exporting..." : "Download"}</span>
              <ChevronDown className="h-3.5 w-3.5 opacity-80" />
            </button>

            {downloadMenuOpen && (
              <div
                role="menu"
                className="absolute right-0 z-40 mt-1.5 w-44 rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setDownloadMenuOpen(false);
                    void downloadDiagramPng(
                      localGraph,
                      `briefready-${category}-dev-diagram.png`
                    );
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs font-medium text-slate-800 hover:bg-slate-100"
                >
                  <ImageIcon className="h-4 w-4 text-slate-500" />
                  <span>Image (.png)</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => void handleDownloadDiagramPdf()}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs font-medium text-slate-800 hover:bg-slate-100"
                >
                  <FileDown className="h-4 w-4 text-slate-500" />
                  <span>PDF (.pdf)</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setDownloadMenuOpen(false);
                    downloadDiagramSvg(
                      localGraph,
                      `briefready-${category}-dev-diagram.svg`
                    );
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs font-medium text-slate-800 hover:bg-slate-100"
                >
                  <FileCode2 className="h-4 w-4 text-slate-500" />
                  <span>Vector (.svg)</span>
                </button>
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => setShowMermaidCode(!showMermaidCode)}
            title="Toggle Mermaid sequenceDiagram code"
            className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
              showMermaidCode
                ? "border-slate-900 bg-slate-900 text-white"
                : "border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
            }`}
          >
            <Code2 className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Legend Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-slate-600">
        <span>
          Shortcuts: <kbd className="rounded border bg-white px-1">V</kbd> Select ·{" "}
          <kbd className="rounded border bg-white px-1">R</kbd> Add Block ·{" "}
          <kbd className="rounded border bg-white px-1">A</kbd> Connect Arrow
          {saving && <span className="ml-2 font-medium text-blue-600">Saving...</span>}
        </span>
        <div className="flex items-center gap-3 font-medium">
          <span className="inline-flex items-center gap-1">
            <span className="inline-block h-2.5 w-2.5 rounded-sm border-2 border-emerald-500 bg-white" />
            Confirmed
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="inline-block h-2.5 w-2.5 rounded-sm border-2 border-dashed border-amber-500 bg-white" />
            To be confirmed
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="inline-block h-2.5 w-2.5 rounded-sm border-2 border-indigo-500 bg-white" />
            Custom
          </span>
        </div>
      </div>

      {/* Canvas Container with Floating Left Vertical Excalidraw Tool Dock */}
      <div className="relative flex-1 overflow-hidden rounded-2xl border border-slate-300 bg-slate-50 shadow-inner">
        <div
          role="toolbar"
          aria-label="Diagram tools"
          className="absolute left-3 top-3 z-30 flex flex-col gap-1 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg"
        >
          <button
            type="button"
            onClick={() => {
              setActiveTool("select");
              setConnectSourceId(null);
            }}
            title="Selection Tool (V) — Move & edit blocks"
            aria-label="Selection tool"
            aria-pressed={activeTool === "select"}
            className={`relative flex h-10 w-10 items-center justify-center rounded-lg transition ${
              activeTool === "select"
                ? "bg-indigo-100 text-indigo-900"
                : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            <MousePointer2 className="h-4 w-4" />
            <span className="absolute bottom-0.5 right-1 text-[9px] font-semibold opacity-60">
              V
            </span>
          </button>

          <button
            type="button"
            onClick={() => {
              setActiveTool("add_block");
              setConnectSourceId(null);
            }}
            title="Add Block Tool (R) — Click canvas to place a new block"
            aria-label="Add block tool"
            aria-pressed={activeTool === "add_block"}
            className={`relative flex h-10 w-10 items-center justify-center rounded-lg transition ${
              activeTool === "add_block"
                ? "bg-indigo-100 text-indigo-900"
                : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            <Square className="h-4 w-4" />
            <span className="absolute bottom-0.5 right-1 text-[9px] font-semibold opacity-60">
              R
            </span>
          </button>

          <button
            type="button"
            onClick={() => {
              setActiveTool("arrow");
              setConnectSourceId(null);
            }}
            title="Arrow Connection Tool (A) — Click source then target block"
            aria-label="Arrow connection tool"
            aria-pressed={activeTool === "arrow"}
            className={`relative flex h-10 w-10 items-center justify-center rounded-lg transition ${
              activeTool === "arrow"
                ? "bg-indigo-100 text-indigo-900"
                : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            <ArrowRight className="h-4 w-4" />
            <span className="absolute bottom-0.5 right-1 text-[9px] font-semibold opacity-60">
              A
            </span>
          </button>
        </div>

        {/* Scrollable Dot-Grid Canvas */}
        <div
          className={`h-full w-full overflow-auto ${
            activeTool === "add_block" ? "cursor-crosshair" : ""
          }`}
          style={{
            minHeight: "calc(100vh - 235px)",
            backgroundImage: "radial-gradient(#cbd5e1 1.1px, transparent 1.1px)",
            backgroundSize: "20px 20px",
          }}
        >
          <div
            onClick={handleCanvasClick}
            className="relative origin-top-left"
            style={{
              width: `${canvasDims.width}px`,
              height: `${canvasDims.height}px`,
              transform: `scale(${zoom})`,
            }}
          >
            <svg
              className="pointer-events-none absolute inset-0 h-full w-full"
              width={canvasDims.width}
              height={canvasDims.height}
            >
              <defs>
                <marker
                  id="flow-arrow-solid"
                  viewBox="0 0 10 10"
                  refX="9"
                  refY="5"
                  markerWidth="7"
                  markerHeight="7"
                  orient="auto-start-reverse"
                >
                  <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155" />
                </marker>
                <marker
                  id="flow-arrow-tbc"
                  viewBox="0 0 10 10"
                  refX="9"
                  refY="5"
                  markerWidth="7"
                  markerHeight="7"
                  orient="auto-start-reverse"
                >
                  <path d="M 0 1 L 10 5 L 0 9 z" fill="#d97706" />
                </marker>
              </defs>
              {localGraph.edges.map((edge) => {
                const src = nodeById.get(edge.source);
                const dst = nodeById.get(edge.target);
                if (!src || !dst) return null;
                const { x1, y1, x2, y2, cx1, cy1, cx2, cy2 } = computePortEndpoints(
                  src,
                  dst
                );
                const isTbc = dst.status === "tbc";
                return (
                  <g key={edge.id}>
                    <circle
                      cx={x1}
                      cy={y1}
                      r={3.5}
                      fill={isTbc ? "#d97706" : "#334155"}
                    />
                    <path
                      d={`M ${x1} ${y1} C ${cx1} ${cy1}, ${cx2} ${cy2}, ${x2} ${y2}`}
                      fill="none"
                      stroke={isTbc ? "#d97706" : "#334155"}
                      strokeWidth={2.2}
                      strokeDasharray={isTbc ? "6 4" : undefined}
                      markerEnd={
                        isTbc ? "url(#flow-arrow-tbc)" : "url(#flow-arrow-solid)"
                      }
                    />
                  </g>
                );
              })}
            </svg>

            {localGraph.edges.map((edge) => {
              const src = nodeById.get(edge.source);
              const dst = nodeById.get(edge.target);
              if (!src || !dst) return null;
              const { midX, midY } = computePortEndpoints(src, dst);

              return (
                <div
                  key={`lbl-${edge.id}`}
                  style={{ left: `${midX}px`, top: `${midY}px` }}
                  className="absolute z-10 -translate-x-1/2 -translate-y-1/2"
                >
                  {editingEdgeId === edge.id ? (
                    <div className="flex items-center gap-1 rounded-lg border border-slate-300 bg-white p-1 shadow-lg">
                      <input
                        id={`edge-label-${edge.id}`}
                        name={`edgeLabel-${edge.id}`}
                        type="text"
                        value={edgeLabelDraft}
                        onChange={(e) => setEdgeLabelDraft(e.target.value)}
                        className="w-28 rounded border border-slate-200 px-1.5 py-0.5 text-[11px]"
                      />
                      <button
                        type="button"
                        onClick={async () => {
                          await commitGraph({
                            ...localGraph,
                            edges: localGraph.edges.map((ed) =>
                              ed.id === edge.id
                                ? { ...ed, label: edgeLabelDraft }
                                : ed
                            ),
                          });
                          setEditingEdgeId(null);
                        }}
                        className="rounded bg-slate-900 p-1 text-white"
                        title="Save label"
                      >
                        <Check className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await commitGraph({
                            ...localGraph,
                            edges: localGraph.edges.filter((ed) => ed.id !== edge.id),
                          });
                          setEditingEdgeId(null);
                        }}
                        className="rounded bg-rose-50 p-1 text-rose-700"
                        title="Delete arrow"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setEditingEdgeId(edge.id);
                        setEdgeLabelDraft(edge.label || "");
                      }}
                      className="rounded-full border border-slate-300 bg-white px-2.5 py-0.5 text-[11px] font-medium text-slate-700 shadow-sm hover:border-blue-500 hover:text-blue-700"
                      title="Click to edit or delete arrow"
                    >
                      {edge.label || "next"}
                    </button>
                  )}
                </div>
              );
            })}

            {localGraph.nodes.map((node) => {
              const st = STATUS_STYLE[node.status];
              const isEditing = editingNodeId === node.id;
              const isConnectOrigin = connectSourceId === node.id;

              return (
                <div
                  key={node.id}
                  data-flow-card="true"
                  onPointerDown={(e) => handleCardPointerDown(e, node)}
                  onClick={(e) => {
                    e.stopPropagation();
                    void handleCardClick(node);
                  }}
                  style={{
                    left: `${node.x}px`,
                    top: `${node.y}px`,
                    width: `${CARD_WIDTH}px`,
                    minHeight: `${CARD_HEIGHT}px`,
                  }}
                  className={`absolute z-20 touch-none overflow-hidden rounded-2xl shadow-md select-none transition-shadow ${
                    st.border
                  } ${
                    activeTool === "arrow"
                      ? isConnectOrigin
                        ? "ring-2 ring-indigo-600 cursor-pointer"
                        : "cursor-pointer hover:ring-2 hover:ring-indigo-400"
                      : isEditing
                      ? "ring-2 ring-slate-900"
                      : "cursor-grab active:cursor-grabbing hover:shadow-lg"
                  }`}
                >
                  <div className={`h-1.5 w-full ${st.topBar}`} />
                  <div className="p-3.5">
                    <div className="flex items-center justify-between gap-1">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                        {node.actor}
                      </span>

                      <div className="flex items-center gap-0.5">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setEditingNodeId(isEditing ? null : node.id);
                          }}
                          title="Edit block"
                          className="rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            void handleDeleteNode(node.id);
                          }}
                          title="Delete block"
                          className="rounded p-1 text-slate-500 hover:bg-rose-50 hover:text-rose-700"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    {isEditing ? (
                      <NodeInlineEditor
                        node={node}
                        onCancel={() => setEditingNodeId(null)}
                        onSave={async (updatedNode) => {
                          await commitGraph({
                            ...localGraph,
                            nodes: localGraph.nodes.map((n) =>
                              n.id === node.id ? updatedNode : n
                            ),
                          });
                          setEditingNodeId(null);
                        }}
                      />
                    ) : (
                      <div className="mt-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${st.badge}`}
                          >
                            {st.label}
                          </span>
                          <span className="text-[10px] font-semibold uppercase text-slate-400">
                            {node.kind}
                          </span>
                        </div>
                        <h4 className="mt-2 text-xs font-bold text-slate-900">
                          {node.title}
                        </h4>
                        <p className="mt-1 whitespace-pre-line text-[11px] leading-relaxed text-slate-600 line-clamp-4">
                          {node.description}
                        </p>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {showMermaidCode && (
        <div className="rounded-xl border border-slate-200 bg-slate-900 p-4 text-slate-100">
          <div className="flex items-center justify-between">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Generated Mermaid sequenceDiagram (Synced with your blocks)
            </p>
            <button
              type="button"
              onClick={handleCopyMermaid}
              className="inline-flex items-center gap-1 rounded bg-slate-800 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-700"
            >
              {copiedMermaid ? (
                <>
                  <Check className="h-3.5 w-3.5 text-emerald-400" /> Copied
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5" /> Copy Mermaid
                </>
              )}
            </button>
          </div>
          <pre className="mt-2 overflow-x-auto text-xs leading-relaxed text-slate-100">
            {formatDevFlowMermaid(localGraph)}
          </pre>
        </div>
      )}
    </div>
  );
};

const NodeInlineEditor: React.FC<{
  node: DevFlowNode;
  onSave: (next: DevFlowNode) => Promise<void>;
  onCancel: () => void;
}> = ({ node, onSave, onCancel }) => {
  const [title, setTitle] = useState(node.title);
  const [description, setDescription] = useState(node.description);
  const [actor, setActor] = useState<DevFlowActor>(node.actor);
  const [kind, setKind] = useState<DevFlowKind>(node.kind);
  const [status, setStatus] = useState<DevFlowStatus>(node.status);

  return (
    <div
      onClick={(e) => e.stopPropagation()}
      className="mt-2 space-y-1.5 rounded-lg border border-slate-200 bg-slate-50 p-2 text-xs select-text"
    >
      <input
        id={`node-title-${node.id}`}
        name={`nodeTitle-${node.id}`}
        type="text"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        placeholder="Block title"
        className="w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs font-semibold"
      />
      <textarea
        id={`node-desc-${node.id}`}
        name={`nodeDesc-${node.id}`}
        rows={3}
        value={description}
        onChange={(e) => setDescription(e.target.value)}
        placeholder="Step details"
        className="w-full rounded border border-slate-300 bg-white px-2 py-1 text-[11px]"
      />
      <div className="grid grid-cols-2 gap-1">
        <select
          id={`node-actor-${node.id}`}
          name={`nodeActor-${node.id}`}
          value={actor}
          onChange={(e) => setActor(e.target.value as DevFlowActor)}
          className="rounded border border-slate-300 bg-white px-1 py-0.5 text-[11px]"
        >
          <option value="Client">Client</option>
          <option value="Developer">Developer</option>
          <option value="Client & Developer">Client & Dev</option>
          <option value="System / QA">System / QA</option>
        </select>
        <select
          id={`node-status-${node.id}`}
          name={`nodeStatus-${node.id}`}
          value={status}
          onChange={(e) => setStatus(e.target.value as DevFlowStatus)}
          className="rounded border border-slate-300 bg-white px-1 py-0.5 text-[11px]"
        >
          <option value="confirmed">Confirmed</option>
          <option value="tbc">To be confirmed</option>
          <option value="user_added">Custom block</option>
        </select>
      </div>
      <select
        id={`node-kind-${node.id}`}
        name={`nodeKind-${node.id}`}
        value={kind}
        onChange={(e) => setKind(e.target.value as DevFlowKind)}
        className="w-full rounded border border-slate-300 bg-white px-1 py-0.5 text-[11px]"
      >
        <option value="clarify">Clarify</option>
        <option value="design">Design</option>
        <option value="build">Build</option>
        <option value="verify">Verify / QA</option>
        <option value="launch">Launch</option>
      </select>
      <div className="flex justify-end gap-1 pt-1">
        <button
          type="button"
          onClick={onCancel}
          className="rounded border border-slate-300 bg-white px-2 py-0.5 text-[11px]"
        >
          Cancel
        </button>
        <button
          type="button"
          onClick={() =>
            void onSave({
              ...node,
              title: title.trim() || node.title,
              description,
              actor,
              kind,
              status,
              edited_by_user: true,
            })
          }
          className="rounded bg-slate-900 px-2 py-0.5 text-[11px] font-semibold text-white"
        >
          Save
        </button>
      </div>
    </div>
  );
};
