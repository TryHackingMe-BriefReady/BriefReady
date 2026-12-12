import React, { useEffect, useState } from "react";
import { Check, Loader2 } from "lucide-react";

const STEPS = [
  { step: 1, label: "Validate" },
  { step: 2, label: "Classify" },
  { step: 3, label: "Baseline KB" },
  { step: 4, label: "Extract" },
  { step: 5, label: "Compare" },
  { step: 6, label: "Verify Quotes" },
  { step: 7, label: "Prioritize" },
  { step: 8, label: "Build Brief" },
];

interface PipelineStepperProps {
  currentStep: number;
  stageLabel: string;
}

export const PipelineStepper: React.FC<PipelineStepperProps> = ({
  currentStep,
  stageLabel,
}) => {
  const [elapsedSec, setElapsedSec] = useState(0);

  useEffect(() => {
    setElapsedSec(0);
    const id = window.setInterval(() => {
      setElapsedSec((s) => s + 1);
    }, 1000);
    return () => window.clearInterval(id);
  }, []);

  const activeStep = Math.max(1, Math.min(8, currentStep || 1));

  return (
    <div
      role="status"
      aria-live="polite"
      className="rounded-xl border border-slate-200 bg-slate-50 p-3 dark:border-slate-700 dark:bg-slate-800/70"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="inline-flex items-center gap-2 font-semibold text-slate-800 dark:text-slate-100">
          <Loader2 className="h-3.5 w-3.5 animate-spin text-slate-700 dark:text-slate-200" />
          {stageLabel}
        </span>
        <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
          {elapsedSec}s elapsed
        </span>
      </div>

      <div className="mt-2.5 grid grid-cols-4 gap-1.5 sm:grid-cols-8">
        {STEPS.map((item) => {
          const done = item.step < activeStep;
          const active = item.step === activeStep;
          return (
            <div key={item.step} className="flex flex-col gap-1">
              <div
                className={`h-1.5 rounded-full transition-colors ${
                  done
                    ? "bg-emerald-500"
                    : active
                    ? "bg-slate-900 dark:bg-sky-400"
                    : "bg-slate-200 dark:bg-slate-700"
                }`}
              />
              <span
                className={`inline-flex items-center gap-1 truncate text-[10px] font-medium ${
                  done
                    ? "text-emerald-700 dark:text-emerald-400"
                    : active
                    ? "text-slate-900 dark:text-slate-100"
                    : "text-slate-400 dark:text-slate-500"
                }`}
              >
                {done && <Check className="h-2.5 w-2.5 shrink-0" />}
                <span className="truncate">{item.label}</span>
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
