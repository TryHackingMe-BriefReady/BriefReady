import { Check } from "lucide-react";
import type { JourneyStep } from "../utils/guidance";

/** A slim "you are here" line. It only shows progress: the tabs are the one way to move around. */
export function JourneyBar({ steps }: { steps: JourneyStep[] }) {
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
          return (
            <li
              key={s.id}
              className="flex items-center gap-1 sm:gap-1.5"
              aria-current={s.state === "current" ? "step" : undefined}
            >
              {i > 0 && <span aria-hidden="true" className="h-px w-3 bg-slate-300 sm:w-6" />}
              <span className="inline-flex items-center gap-1.5">
                <span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${dot}`}>
                  {s.state === "done" ? <Check className="h-3 w-3" aria-hidden="true" /> : i + 1}
                </span>
                <span
                  className={
                    s.state === "current"
                      ? "inline font-semibold text-[#14213d] dark:text-slate-100"
                      : "hidden text-slate-600 sm:inline"
                  }
                >
                  {s.label}
                </span>
              </span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}