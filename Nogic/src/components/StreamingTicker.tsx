import { Leaf } from "lucide-react";
import { useTranslation } from "react-i18next";

function formatStep(step: string, thinkingLabel: string): string {
  const label = step.trim().replace(/\.{3}$/, "");
  if (!label) return thinkingLabel;
  return `${label[0].toUpperCase()}${label.slice(1)}...`;
}

export function StreamingTicker({
  pipelineStatus,
  currentStep = "",
  isExtractive = false,
}: {
  pipelineStatus?: { worker: string; action: string };
  currentStep?: string;
  isExtractive?: boolean;
}) {
  const { t } = useTranslation();
  const status = pipelineStatus ??
    (currentStep.trim()
      ? { worker: "Supervisor", action: formatStep(currentStep, t("streaming.thinking")) }
      : undefined);

  if (!status) return null;

  return (
    <div
      aria-live="polite"
      aria-label={t("streaming.workerAction", {
        worker: status.worker,
        action: status.action,
      })}
      className="flex w-fit items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--bg-muted)] px-3 py-1.5 font-mono text-[11px] text-[var(--text-secondary)]"
    >
      <Leaf
        className="h-3.5 w-3.5 animate-pulse text-[var(--accent)]"
        aria-hidden="true"
      />
      <span className="uppercase tracking-wider text-[var(--text-tertiary)]">
        [{status.worker}]
      </span>
      <span>{status.action}</span>
      {isExtractive && (
        <span className="border-s border-[var(--border)] ps-2 text-[var(--text-tertiary)]">
          {t("streaming.extractiveMode")}
        </span>
      )}
    </div>
  );
}
