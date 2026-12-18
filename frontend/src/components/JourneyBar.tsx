import { Check } from "lucide-react";
import type { JourneyStep, TabId } from "../utils/guidance";

/** A slim "you are here" line. Steps with a tab are shortcuts to it. */
export function JourneyBar({ steps, onGo }: { steps: JourneyStep[]; onGo: (tab: TabId) => void }) {
  return (
    <nav aria-label="Your progress" className="px-1">
      <ol className="flex items-center gap-1 text-[11px] font-medium sm:gap-1.5">
        {steps.map((s, i) => {
          const dot =
            s.state === "done"
              ? "bg-[#0e7c7b] text-white"
              : s.state === "current"
              ? "bg-[#14213d] text-white dark:bg-slate-200 dark:text-slate-900"
              : "border border-slate-300 text-slate-500";
          const inner = (
            <>
              <span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${dot}`}>
                {s.state === "done" ? <Check className="h-3 w-3" aria-hidden="true" /> : i + 1}
              </span>
              <span
                className={`${s.state === "current" ? "inline font-semibold text-[#14213d] dark:text-slate-100" : "hidden text-slate-600 sm:inline"}`}
              >
                {s.label}
              </span>
            </>
          );
          return (
            <li key={s.id} className="flex items-center gap-1 sm:gap-1.5" aria-current={s.state === "current" ? "step" : undefined}>
              {i > 0 && <span aria-hidden="true" className="h-px w-3 bg-slate-300 sm:w-6" />}
              {s.tab ? (
                <button
                  type="button"
                  onClick={() => onGo(s.tab as TabId)}
                  className="inline-flex items-center gap-1.5 rounded-full py-0.5 pr-1 hover:bg-slate-200/60"
                  title={`Go to ${s.label}`}
                >
                  {inner}
                </button>
              ) : (
                <span className="inline-flex items-center gap-1.5">{inner}</span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}