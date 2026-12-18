import type { ReadinessView, TabId } from "../utils/guidance";

const TONE = {
  ok: "border-[#b7e1cc] bg-[#d8f0e4] text-[#0f5132] dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200",
  warn: "border-[#f5dfa1] bg-[#fef3d2] text-[#7c5206] dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200",
  stop: "border-[#f5c6c2] bg-[#fdecea] text-[#b42318] dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-200",
};

/* Solid button per tone: strong contrast on its panel in both light and dark mode. */
const BUTTON = {
  ok: "bg-emerald-700 hover:bg-emerald-800",
  warn: "bg-amber-700 hover:bg-amber-800",
  stop: "bg-rose-700 hover:bg-rose-800",
};

/** Answers "can I quote yet, why not, and what do I do next?" in one block. */
export function ReadinessCard({ view, onGo }: { view: ReadinessView; onGo: (tab: TabId) => void }) {
  return (
    <div className={`mt-3 rounded-lg border px-3 py-2.5 ${TONE[view.tone]}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="text-sm font-semibold">{view.headline}</p>
          <p className="text-xs">{view.why}</p>
        </div>
        <button
          type="button"
          onClick={() => onGo(view.next.tab)}
          className={`inline-flex h-9 shrink-0 items-center rounded-lg px-4 text-xs font-semibold text-white shadow-sm transition ${BUTTON[view.tone]}`}
        >
          {view.next.label} →
        </button>
      </div>
      <div
        role="progressbar"
        aria-label="Findings confirmed or answered"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={view.percent}
        className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-black/10"
      >
        <div className="h-full rounded-full bg-current opacity-70" style={{ width: `${view.percent}%` }} />
      </div>
      <p className="mt-1 text-[11px]">
        {view.done} of {view.total} findings confirmed or answered
      </p>
    </div>
  );
}