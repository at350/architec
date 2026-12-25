import { Check } from "lucide-react";

interface LoadingPipelineProps {
  stages: string[];
  activeStageIdx: number;
}

export function LoadingPipeline({ stages, activeStageIdx }: LoadingPipelineProps) {
  return (
    <div>
      <div
        className="h-2 overflow-hidden rounded-full bg-line"
        role="progressbar"
        aria-label="Audit progress"
        aria-valuemin={0}
        aria-valuemax={stages.length}
        aria-valuenow={activeStageIdx}
        aria-valuetext={stages[activeStageIdx]}
      >
        <div
          className="h-full rounded-full bg-heat transition-[width] duration-500"
          style={{ width: `${((activeStageIdx + 0.5) / stages.length) * 100}%` }}
        />
      </div>

      <ol className="mt-8 space-y-4">
        {stages.map((stage, index) => {
          const isDone = index < activeStageIdx;
          const isActive = index === activeStageIdx;
          return (
            <li
              key={stage}
              aria-current={isActive ? "step" : undefined}
              className={`flex items-center gap-3 ${isActive ? "font-semibold" : isDone ? "text-body" : "text-muted"}`}
            >
              <span className="flex h-5 w-5 items-center justify-center" aria-hidden>
                {isDone ? (
                  <Check className="h-5 w-5" />
                ) : (
                  <span className={`h-2.5 w-2.5 rounded-full ${isActive ? "bg-heat" : "border border-muted"}`} />
                )}
              </span>
              {stage}
              {isDone && <span className="sr-only">(done)</span>}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
