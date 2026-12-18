import { useEffect } from "react";
import { TOUR_STEPS } from "../tour";

interface Props {
  step: number;
  onStep: (next: number) => void;
  onClose: () => void;
}

/** Three short tips, one at a time, ringing the thing they talk about. */
export function QuickTour({ step, onStep, onClose }: Props) {
  const tip = TOUR_STEPS[step];
  const last = step === TOUR_STEPS.length - 1;

  useEffect(() => {
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const timer = window.setTimeout(() => {
      const el = document.querySelector<HTMLElement>(`[data-tour-target="${tip.target}"]`);
      el?.classList.add("tour-ring");
      el?.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
    }, 120);
    return () => {
      window.clearTimeout(timer);
      document.querySelectorAll(".tour-ring").forEach((e) => e.classList.remove("tour-ring"));
    };
  }, [tip.target]);

  return (
    <section
      role="region"
      aria-label="Quick tips"
      aria-live="polite"
      className="fixed inset-x-4 bottom-4 z-40 rounded-2xl border border-slate-200 bg-white p-4 shadow-xl sm:inset-x-auto sm:left-4 sm:w-80"
    >
      <p className="text-[11px] font-semibold uppercase tracking-wide text-[#0a5f5e] dark:text-teal-300">
        Tip {step + 1} of {TOUR_STEPS.length}
      </p>
      <h2 className="mt-1 text-sm font-bold text-slate-900">{tip.title}</h2>
      <p className="mt-1 text-xs leading-relaxed text-slate-600">{tip.body}</p>
      <div className="mt-3 flex items-center justify-between">
        <button type="button" onClick={onClose} className="text-xs font-medium text-slate-600 underline-offset-2 hover:underline">
          Skip tips
        </button>
        <div className="flex gap-2">
          {step > 0 && (
            <button
              type="button"
              onClick={() => onStep(step - 1)}
              className="h-8 rounded-lg border border-slate-300 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100"
            >
              Back
            </button>
          )}
          <button
            type="button"
            onClick={() => (last ? onClose() : onStep(step + 1))}
            className="h-8 rounded-lg bg-[#0e7c7b] px-3.5 text-xs font-semibold text-white hover:bg-[#0a5f5e]"
          >
            {last ? "Got it" : "Next"}
          </button>
        </div>
      </div>
    </section>
  );
}