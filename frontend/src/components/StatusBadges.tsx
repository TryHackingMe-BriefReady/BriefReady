import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  MinusCircle,
  ShieldCheck,
  UserCheck,
  Pencil,
  Clock,
} from "lucide-react";
import type {
  FindingStatus,
  PriorityLevel,
  ProvenanceType,
  ResolutionState,
} from "../types";

export const StatusBadge: React.FC<{ status: FindingStatus }> = ({ status }) => {
  const styles: Record<
    FindingStatus,
    { bg: string; label: string; Icon: React.FC<{ className?: string }> }
  > = {
    confirmed: {
      bg: "bg-emerald-50 text-emerald-800 border-emerald-300",
      label: "Confirmed",
      Icon: CheckCircle2,
    },
    unclear: {
      bg: "bg-amber-50 text-amber-900 border-amber-300",
      label: "Unclear",
      Icon: HelpCircle,
    },
    conflicting: {
      bg: "bg-rose-50 text-rose-800 border-rose-300",
      label: "Conflicting",
      Icon: AlertTriangle,
    },
    missing: {
      bg: "bg-slate-100 text-slate-700 border-slate-300",
      label: "Missing",
      Icon: MinusCircle,
    },
  };
  const cfg = styles[status];
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cfg.bg}`}
    >
      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
};

export const PriorityBadge: React.FC<{ priority?: PriorityLevel | null }> = ({
  priority,
}) => {
  if (!priority) return null;
  const styles: Record<PriorityLevel, string> = {
    critical: "bg-red-100 text-red-900 border-red-300",
    important: "bg-indigo-50 text-indigo-800 border-indigo-200",
    optional: "bg-slate-100 text-slate-600 border-slate-200",
  };
  const labels: Record<PriorityLevel, string> = {
    critical: "Critical",
    important: "Important",
    optional: "Optional",
  };
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-medium uppercase tracking-wide ${styles[priority]}`}
    >
      {labels[priority]}
    </span>
  );
};

export const ResolutionBadge: React.FC<{ state: ResolutionState }> = ({ state }) => {
  if (state === "open") return null;
  if (state === "resolved") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-sky-300 bg-sky-50 px-2.5 py-0.5 text-xs font-semibold text-sky-900">
        <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
        <span>Developer-confirmed</span>
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
      <Clock className="h-3.5 w-3.5" aria-hidden="true" />
      <span>Deferred</span>
    </span>
  );
};

export const ProvenanceBadge: React.FC<{ provenance: ProvenanceType }> = ({
  provenance,
}) => {
  const map: Record<
    ProvenanceType,
    { label: string; cls: string; Icon: React.FC<{ className?: string }> }
  > = {
    quote_backed: {
      label: "Quote-backed",
      cls: "bg-emerald-50 text-emerald-800 border-emerald-200",
      Icon: ShieldCheck,
    },
    developer_confirmed: {
      label: "Developer-confirmed",
      cls: "bg-sky-50 text-sky-800 border-sky-200",
      Icon: UserCheck,
    },
    edited_by_user: {
      label: "Edited by you",
      cls: "bg-violet-50 text-violet-800 border-violet-200",
      Icon: Pencil,
    },
    to_be_confirmed: {
      label: "To be confirmed",
      cls: "bg-slate-100 text-slate-600 border-slate-200",
      Icon: Clock,
    },
  };
  const cfg = map[provenance];
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${cfg.cls}`}
    >
      <Icon className="h-3 w-3" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
};
