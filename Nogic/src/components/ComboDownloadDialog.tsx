import { useTranslation } from "react-i18next";
import {
  estimateModelSizeGb,
  formatModelSizeGb,
} from "@/components/ComboCard.tsx";
import type { ComboPreset } from "@/data/combos.ts";

export interface ComboModelProgress {
  status: string;
  percent: number | null;
}

interface ComboDownloadDialogProps {
  combo: ComboPreset;
  missing: string[];
  unavailableModels: string[];
  progress: Record<string, ComboModelProgress>;
  warning: boolean;
  vramGb: number | null;
  error: string | null;
  isDownloading: boolean;
  isApplying: boolean;
  onCancel: () => void;
  onDownload: () => void;
  onApplyAvailable: () => void;
  onContinue: () => void;
}

export function ComboDownloadDialog({
  combo,
  missing,
  unavailableModels,
  progress,
  warning,
  vramGb,
  error,
  isDownloading,
  isApplying,
  onCancel,
  onDownload,
  onApplyAvailable,
  onContinue,
}: ComboDownloadDialogProps) {
  const { t } = useTranslation();
  const downloadSize = [...new Set(missing)].reduce(
    (total, model) => total + estimateModelSizeGb(model),
    0,
  );
  const hasAvailableMissing = missing.some(
    (model) => !unavailableModels.includes(model),
  );

  return (
    <div
      className="fixed inset-0 z-[110] flex items-center justify-center bg-[var(--overlay)] p-4"
      role="presentation"
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="combo-dialog-title"
        className="max-h-[85vh] w-full max-w-lg overflow-y-auto rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] p-5"
      >
        <h3 id="combo-dialog-title" className="text-base font-semibold text-[var(--text-primary)]">
          {missing.length
            ? t("settings.combos.downloadModalTitle", { count: missing.length })
            : combo.name}
        </h3>
        {missing.length ? (
          <p className="mt-2 text-sec text-[var(--text-secondary)]">
            {t("settings.combos.downloadModalBody", {
              size: formatModelSizeGb(downloadSize),
            })}
          </p>
        ) : null}
        {warning ? (
          <p className="mt-3 rounded-lg bg-[var(--warning-bg)] p-3 text-sec text-[var(--warning)]">
            {vramGb === null
              ? t("settings.combos.unknownHardwareWarning")
              : t("settings.combos.hardwareWarning", {
                  size: vramGb.toFixed(1),
                  peak: combo.maxParallelVramGb.toFixed(1),
                })}
          </p>
        ) : null}
        {missing.length ? (
          <ul className="mt-4 space-y-3">
            {missing.map((model) => {
              const modelProgress = progress[model];
              const unavailable = unavailableModels.includes(model);
              return (
                <li key={model} className="rounded-lg border border-[var(--border)] p-3">
                  <div className="flex justify-between gap-3 text-sec">
                    <span className="font-medium text-[var(--text-primary)]">{model}</span>
                    <span className="text-[var(--text-secondary)]">
                      ~{formatModelSizeGb(estimateModelSizeGb(model))}GB
                    </span>
                  </div>
                  {unavailable ? (
                    <p className="mt-1 text-meta text-[var(--warning)]">
                      {t("settings.combos.unavailable")}
                    </p>
                  ) : modelProgress ? (
                    <>
                      <div
                        className="mt-2 h-1.5 overflow-hidden rounded bg-[var(--bg-muted)]"
                        role="progressbar"
                        aria-label={model}
                        aria-valuemin={0}
                        aria-valuemax={100}
                        aria-valuenow={modelProgress.percent ?? 0}
                      >
                        <div
                          className={`h-full bg-[var(--fill)] ${modelProgress.percent === null ? "w-1/3 animate-pulse" : ""}`}
                          style={
                            modelProgress.percent === null
                              ? undefined
                              : { width: `${modelProgress.percent}%` }
                          }
                        />
                      </div>
                      <p className="mt-1 text-meta text-[var(--text-secondary)]">
                        {modelProgress.status}
                      </p>
                    </>
                  ) : null}
                </li>
              );
            })}
          </ul>
        ) : null}
        {error ? (
          <p role="alert" className="mt-3 text-sec text-[var(--warning)]">
            {error}
          </p>
        ) : null}
        <div className="mt-5 flex flex-wrap justify-end gap-2">
          <button
            type="button"
            disabled={isDownloading || isApplying}
            onClick={onCancel}
            className="rounded-lg border border-[var(--border)] px-3 py-2 text-sec text-[var(--text-secondary)] disabled:opacity-50"
          >
            {t("common.cancel")}
          </button>
          {unavailableModels.some((model) => missing.includes(model)) ? (
            <button
              type="button"
              disabled={isDownloading || isApplying}
              onClick={onApplyAvailable}
              className="rounded-lg bg-[var(--fill)] px-3 py-2 text-sec font-medium text-[var(--on-accent)] disabled:opacity-50"
            >
              {t("settings.combos.applyAvailableModels")}
            </button>
          ) : null}
          {missing.length ? (
            <button
              type="button"
              disabled={isDownloading || isApplying || !hasAvailableMissing}
              onClick={onDownload}
              className="rounded-lg bg-[var(--fill)] px-3 py-2 text-sec font-medium text-[var(--on-accent)] disabled:opacity-50"
            >
              {t("settings.combos.downloadAll")}
            </button>
          ) : warning ? (
            <button
              type="button"
              disabled={isDownloading || isApplying}
              onClick={onContinue}
              className="rounded-lg bg-[var(--fill)] px-3 py-2 text-sec font-medium text-[var(--on-accent)] disabled:opacity-50"
            >
              {t("settings.combos.continueAnyway")}
            </button>
          ) : null}
        </div>
      </section>
    </div>
  );
}
