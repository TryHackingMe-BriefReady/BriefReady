import React, { useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Check,
  Copy,
  Pencil,
  Plus,
  Trash2,
  X,
} from "lucide-react";
import type { DeliverableItem } from "../types";
import { formatChecklistMarkdown } from "../utils/formatters";

interface ChecklistTabProps {
  items: DeliverableItem[];
  onUpdateDeliverables: (next: DeliverableItem[]) => Promise<void>;
  onToast: (msg: string, undo?: () => void) => void;
}

export const ChecklistTab: React.FC<ChecklistTabProps> = ({
  items,
  onUpdateDeliverables,
  onToast,
}) => {
  const [newText, setNewText] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editValue, setEditValue] = useState("");
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(formatChecklistMarkdown(items));
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  };

  const toggleChecked = async (id: string) => {
    await onUpdateDeliverables(
      items.map((d) => (d.id === id ? { ...d, checked: !d.checked } : d))
    );
  };

  const short = (t: string) => (t.length > 40 ? `${t.slice(0, 40)}…` : t);
  const undoTo = (previous: DeliverableItem[]) => () => {
    void onUpdateDeliverables(previous).catch(() => {});
  };

  const deleteItem = async (id: string) => {
    const previous = items;
    const gone = items.find((d) => d.id === id);
    await onUpdateDeliverables(items.filter((d) => d.id !== id));
    if (gone) onToast(`Removed “${short(gone.text)}”`, undoTo(previous));
  };

  const moveItem = async (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= items.length) return;
    const copy = [...items];
    const [removed] = copy.splice(idx, 1);
    copy.splice(target, 0, removed);
    await onUpdateDeliverables(copy);
  };

  const saveRename = async (id: string) => {
    if (!editValue.trim()) return;
    const previous = items;
    await onUpdateDeliverables(
      items.map((d) => (d.id === id ? { ...d, text: editValue.trim() } : d))
    );
    setEditingId(null);
    onToast("Renamed", undoTo(previous));
  };

  const addItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newText.trim()) return;
    const next: DeliverableItem = {
      id: `user_${Date.now()}`,
      text: newText.trim(),
      origin: "user_added",
      checked: false,
    };
    await onUpdateDeliverables([...items, next]);
    setNewText("");
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5">
        <p className="text-xs text-slate-600">
          Built strictly from <span className="font-semibold">confirmed</span> and{" "}
          <span className="font-semibold">developer-confirmed</span> items.
        </p>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#0e7c7b] px-3 text-xs font-medium text-white hover:bg-[#0a5f5e]"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5" /> Copied Checklist
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" /> Copy Checklist
            </>
          )}
        </button>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4">
        {items.length === 0 ? (
          <p className="py-4 text-center text-sm text-slate-500">
            No confirmed deliverables yet. Resolve open items in the Findings tab or add a confirmed deliverable below.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {items.map((item, idx) => (
              <li
                key={item.id}
                className="group flex flex-wrap items-center justify-between gap-2 py-2.5"
              >
                <div className="flex min-w-0 flex-1 items-start gap-2.5">
                  <input
                    id={`deliv-toggle-${item.id}`}
                    name={`delivToggle-${item.id}`}
                    type="checkbox"
                    checked={item.checked}
                    onChange={() => toggleChecked(item.id)}
                    aria-label={`Toggle ${item.text}`}
                    className="mt-1 h-4 w-4 rounded border-slate-300"
                  />
                  {editingId === item.id ? (
                    <div className="flex flex-1 items-center gap-2">
                      <input
                        id={`deliv-edit-${item.id}`}
                        name={`delivEdit-${item.id}`}
                        type="text"
                        value={editValue}
                        onChange={(e) => setEditValue(e.target.value)}
                        className="flex-1 rounded border border-slate-300 px-2 py-1 text-sm"
                      />
                      <button
                        type="button"
                        onClick={() => saveRename(item.id)}
                        className="rounded bg-slate-900 px-2 py-1 text-xs text-white"
                      >
                        <Check className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="rounded border border-slate-300 px-2 py-1 text-xs text-slate-600"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ) : (
                    <div className="min-w-0 flex-1">
                      <p
                        className={`text-sm ${
                          item.checked
                            ? "text-slate-400 line-through"
                            : "text-slate-900"
                        }`}
                      >
                        {item.text}
                      </p>
                      <span className="text-[11px] text-slate-500">
                        {item.origin === "confirmed_quote"
                          ? "From client quote"
                          : item.origin === "developer_confirmed"
                          ? "Developer-confirmed"
                          : "Added by you"}
                      </span>
                      {item.pending_note && (
                        <span className="ml-2 rounded bg-amber-50 px-1.5 py-0.5 text-[11px] text-amber-800">
                          Pending: {item.pending_note}
                        </span>
                      )}
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-0.5 opacity-50 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
                  <button
                    type="button"
                    disabled={idx === 0}
                    onClick={() => moveItem(idx, -1)}
                    aria-label="Move up"
                    className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-30"
                  >
                    <ArrowUp className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    disabled={idx === items.length - 1}
                    onClick={() => moveItem(idx, 1)}
                    aria-label="Move down"
                    className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-30"
                  >
                    <ArrowDown className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setEditingId(item.id);
                      setEditValue(item.text);
                    }}
                    aria-label={`Rename ${item.text}`}
                    className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => deleteItem(item.id)}
                    aria-label={`Delete ${item.text}`}
                    className="rounded p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-700"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}

        <form onSubmit={addItem} className="mt-4 flex gap-2 border-t border-slate-100 pt-3">
          <input
            id="add-deliverable-input"
            name="addDeliverableInput"
            aria-label="Add a confirmed deliverable"
            type="text"
            value={newText}
            onChange={(e) => setNewText(e.target.value)}
            placeholder="Add a confirmed deliverable..."
            className="h-9 min-w-0 flex-1 rounded-lg border border-slate-300 px-3 text-sm focus:border-blue-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={!newText.trim()}
            className="inline-flex h-9 items-center gap-1 rounded-lg bg-[#0e7c7b] px-3.5 text-xs font-medium text-white hover:bg-[#0a5f5e] disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" /> Add
          </button>
        </form>
      </div>
    </div>
  );
};