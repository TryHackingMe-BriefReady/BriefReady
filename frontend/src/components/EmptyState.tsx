import type { ComponentType } from "react";

interface Props {
  icon: ComponentType<{ className?: string }>;
  title: string;
  hint: string;
  action?: { label: string; onClick: () => void };
}

/** One calm pattern for every "nothing here yet" screen. */
export function EmptyState({ icon: Icon, title, hint, action }: Props) {
  return (
    <div className="flex flex-col items-center rounded-xl border border-dashed border-slate-300 px-6 py-8 text-center dark:border-slate-700">
      <Icon className="h-6 w-6 text-slate-400" aria-hidden="true" />
      <p className="mt-2 text-sm font-semibold text-slate-800">{title}</p>
      <p className="mt-1 max-w-sm text-xs leading-relaxed text-slate-600">{hint}</p>
      {action && (
        <button
          type="button"
          onClick={action.onClick}
          className="mt-3 h-8 rounded-lg bg-[#0e7c7b] px-3.5 text-xs font-semibold text-white hover:bg-[#0a5f5e]"
        >
          {action.label}
        </button>
      )}
    </div>
  );
}