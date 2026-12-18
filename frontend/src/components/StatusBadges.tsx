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

export const STATUS_HELP: Record<FindingStatus, string> = {
  confirmed: "The client clearly said it, and the quote proves it.",
  unclear: "The client mentioned it, but the wording can be read more than one way.",
  missing: "Nothing in the request covers this yet, so it cannot be quoted.",
  conflicting: "Two statements disagree. Settle which one wins before you quote.",
};

export const WHY_TIPS: Record<FindingStatus, string> = {
  confirmed: STATUS_HELP.confirmed,
  unclear: "The client’s own words (quoted above) allow more than one reading. Ask for an exact value, a number or an example.",
  missing: "Nothing in the message covers this area, so there is no quote to back it. Ask for it before you estimate.",
  conflicting: "Two of the client’s statements cannot both be true. Ask which one they mean, then resolve it here.",
};

export const StatusBadge: React.FC<{ status: FindingStatus }> = ({ status }) => {
  const styles: Record<
    FindingStatus,
    { bg: string; label: string; Icon: React.FC<{ className?: string }> }
  > = {
    confirmed: {
      bg: "bg-[#d8f0e4] text-[#0f5132] border-[#b7e1cc]",
      label: "Confirmed",
      Icon: CheckCircle2,
    },
    unclear: {
      bg: "bg-[#fef3d2] text-[#7c5206] border-[#f5dfa1]",
      label: "Unclear",
      Icon: HelpCircle,
    },
    conflicting: {
      bg: "bg-[#fdecea] text-[#b42318] border-[#f5c6c2]",
      label: "Conflicting",
      Icon: AlertTriangle,
    },
    missing: {
      bg: "bg-[#ede9fe] text-[#5b21b6] border-[#ddd6fe]",
      label: "Missing",
      Icon: MinusCircle,
    },
  };
  const cfg = styles[status];
  const Icon = cfg.Icon;
  return (
    <span
      title={STATUS_HELP[status]}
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
    critical: "bg-[#fde8e8] text-[#b42318] border-[#f5c6c2]",
    important: "bg-[#fef3d2] text-[#7c5206] border-[#f5dfa1]",
    optional: "bg-[#f4f3ee] text-[#5c6370] border-[#e2dfd7]",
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
      <span className="inline-flex items-center gap-1 rounded-full border border-[#b3d5d4] bg-[#ddf3f1] px-2.5 py-0.5 text-xs font-semibold text-[#0a5f5e]">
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
      cls: "bg-[#d8f0e4] text-[#0f5132] border-[#b7e1cc]",
      Icon: ShieldCheck,
    },
    developer_confirmed: {
      label: "Developer-confirmed",
      cls: "bg-[#ddf3f1] text-[#0a5f5e] border-[#b3d5d4]",
      Icon: UserCheck,
    },
    edited_by_user: {
      label: "Edited by you",
      cls: "bg-[#ede9fe] text-[#5b21b6] border-[#ddd6fe]",
      Icon: Pencil,
    },
    to_be_confirmed: {
      label: "To be confirmed",
      cls: "bg-[#f4f3ee] text-[#5c6370] border-[#e2dfd7]",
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

export function evidenceFlagLabel(flag: string): string {
  const [kind, value] = flag.split(":");
  if (kind === "ungrounded_number" || kind === "ungrounded_term") {
    return `\u201c${value}\u201d is not in the quoted text`;
  }
  if (kind === "low_overlap") return "Quote shares few words with this statement";
  if (kind === "short_quote") return "Quote is very short for this claim";
  return "Evidence needs review";
}

/** Shown when the statement says more than its quote does (never changes the status). */
export const EvidenceBadge: React.FC<{ flags?: string[] }> = ({ flags }) => {
  if (!flags || flags.length === 0) return null;
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800"
      title={flags.map(evidenceFlagLabel).join("\n")}
    >
      <AlertTriangle className="h-3 w-3" aria-hidden="true" /> Check wording
    </span>
  );
};

/** Shows when a finding came from, or was settled by, a client reply (version 2+). */
export const ReplyVersionBadge: React.FC<{
  originVersion?: number;
  resolutionSource?: "developer" | "client_reply";
  replyVersion?: number | null;
}> = ({ originVersion, resolutionSource, replyVersion }) => {
  const added = (originVersion ?? 1) > 1;
  const resolvedByReply = resolutionSource === "client_reply";
  if (!added && !resolvedByReply) return null;
  return (
    <>
      {added && (
        <span
          className="inline-flex items-center rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-900 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200"
          title="This item was not in the original request. It was introduced by a client reply."
        >
          Added in reply v{originVersion}
        </span>
      )}
      {resolvedByReply && (
        <span
          className="inline-flex items-center rounded-full border border-sky-300 bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-900 dark:border-sky-700 dark:bg-sky-950/40 dark:text-sky-200"
          title="Resolved automatically from a verified quote in a client reply."
        >
          Resolved by reply v{replyVersion ?? 2}
        </span>
      )}
    </>
  );
};