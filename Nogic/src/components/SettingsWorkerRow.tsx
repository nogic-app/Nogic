import { ChevronDown } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button.tsx";
import type { WorkerModelSettingKey } from "@/contexts/settingsSchema.ts";
import {
  MODEL_CATALOG,
  SUGGESTIONS,
  type WorkerType,
} from "@/data/modelSuggestions.ts";
import { modelPullProgress } from "@/modelPullProgress.ts";
import { isModelInstalled } from "@/modelSettingsUtils.ts";

interface SettingsWorkerRowProps {
  modelKey: WorkerModelSettingKey;
  workerType: WorkerType;
  name: string;
  description: string;
  required?: boolean;
  model: string;
  installedModels: string[];
  isRefreshing: boolean;
  status: "checking" | "running" | "offline";
  pullingModel: string | null;
  pullStatus: string;
  isCancelling: boolean;
  removingModel: string | null;
  onModelChange: (key: WorkerModelSettingKey, model: string) => void;
  onOpenModal: (workerType: WorkerType) => void;
  onPull: (model: string) => void;
  onCancel: () => void;
  onRemove: (model: string) => void;
}

export function SettingsWorkerRow({
  modelKey,
  workerType,
  name,
  description,
  required = false,
  model,
  installedModels,
  isRefreshing,
  status,
  pullingModel,
  pullStatus,
  isCancelling,
  removingModel,
  onModelChange,
  onOpenModal,
  onPull,
  onCancel,
  onRemove,
}: SettingsWorkerRowProps) {
  const { t } = useTranslation();
  const suggestions = SUGGESTIONS[workerType];
  const selectedModel =
    suggestions.find((suggestion) => suggestion.name === model) ??
    (model
      ? { name: model, size: "", capabilities: [] }
      : suggestions[0]);
  const modelInstalled = isModelInstalled(
    selectedModel.name,
    installedModels,
  );
  const isWhisperModel = MODEL_CATALOG.some(
    (catalogModel) =>
      catalogModel.name === selectedModel.name &&
      catalogModel.types.includes("whisper"),
  );
  const isPulling = pullingModel === selectedModel.name;
  const progress = modelPullProgress(pullStatus);
  const isRemoving = removingModel === selectedModel.name;
  const statusLabel = t(
    modelInstalled ? "settings.installed" : "settings.notInstalled",
  );

  return (
    <div className="border-b border-[var(--border)] py-4 last:border-b-0">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 w-full overflow-hidden">
        <div className="flex flex-col flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <label
              htmlFor={`settings-${modelKey}`}
              className="text-sm font-medium text-[var(--text-primary)]"
            >
              {t(`settings.${name}`)}
            </label>
            {required ? (
              <span className="bg-[var(--accent-subtle)] text-[var(--accent)] text-[10px] font-semibold uppercase px-1.5 py-0.5 rounded ml-2">
                {t("settings.required")}
              </span>
            ) : null}
            <span
              className="inline-flex items-center gap-1.5 text-meta text-[var(--text-secondary)]"
              aria-live="polite"
            >
              <span
                aria-hidden="true"
                className={`h-2 w-2 rounded-full ${
                  modelInstalled
                    ? "bg-[var(--accent)]"
                    : "bg-[var(--warning)]"
                }`}
              />
              {statusLabel}
            </span>
          </div>
          <p className="mt-0.5 text-sec text-[var(--text-secondary)]">
            {t(`settings.${description}`)}
          </p>
          {workerType === "scribe" ? (
            <p className="mt-1 text-meta text-[var(--text-tertiary)]">
              {t("settings.whisperHuggingFaceNote")}
            </p>
          ) : null}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <div className="relative w-[120px] md:w-[180px]">
            <select
              id={`settings-${modelKey}`}
              value={selectedModel.name}
              disabled={isRefreshing}
              onChange={(event) => {
                if (event.target.value === "__custom__") {
                  onOpenModal(workerType);
                } else {
                  onModelChange(modelKey, event.target.value);
                }
              }}
              className="w-full max-w-[200px] appearance-none rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 pe-9 text-sm text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none disabled:text-[var(--text-tertiary)]"
            >
              {suggestions.map((suggestion) => (
                <option key={suggestion.name} value={suggestion.name}>
                  {suggestion.name}
                </option>
              ))}
              {!suggestions.some((suggestion) => suggestion.name === model) &&
              model ? (
                <option value={model}>{model}</option>
              ) : null}
              <option value="__custom__">
                {t("settings.chooseAnotherModel")}
              </option>
            </select>
            <ChevronDown
              size={16}
              aria-hidden="true"
              className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[var(--text-secondary)]"
            />
          </div>
          {!modelInstalled ? (
            isPulling ? (
              <div className="flex items-center gap-2">
                <div className="flex w-16 flex-col items-end md:w-32">
                  <span className="text-[10px] text-[var(--text-secondary)]">
                    {t("settings.modelDownloadingProgress", { progress })}
                  </span>
                  <div
                    role="progressbar"
                    aria-label={t("settings.modelDownloadingProgress", {
                      progress,
                    })}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={progress}
                    className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg)]"
                  >
                    <div
                      className="h-full bg-[var(--accent)] transition-all duration-300"
                      style={{ width: `${progress}%` }}
                    />
                  </div>
                </div>
                <button
                  type="button"
                  disabled={isCancelling || isRemoving}
                  onClick={onCancel}
                  className="rounded-lg border border-[var(--danger)] px-3 py-1.5 text-xs font-medium text-[var(--danger)] transition-colors hover:bg-[var(--danger)] hover:text-white disabled:cursor-wait disabled:opacity-60"
                >
                  {isCancelling
                    ? t("settings.cancelling")
                    : t("settings.cancel")}
                </button>
              </div>
            ) : (
              <Button
                variant="accent"
                disabled={
                  !selectedModel.name ||
                  (!isWhisperModel && status !== "running") ||
                  pullingModel !== null ||
                  removingModel !== null
                }
                onClick={() => onPull(selectedModel.name)}
              >
                {t("settings.download")}
              </Button>
            )
          ) : (
            <Button
              variant="outline"
              disabled={
                isRefreshing ||
                (!isWhisperModel && status !== "running") ||
                pullingModel !== null ||
                removingModel !== null
              }
              onClick={() => onRemove(selectedModel.name)}
            >
              {isRemoving ? t("settings.removingModel") : t("settings.remove")}
            </Button>
          )}
        </div>
      </div>
      {isPulling && pullStatus ? (
        <p role="status" className="sr-only">
          {pullStatus}
        </p>
      ) : null}
    </div>
  );
}
