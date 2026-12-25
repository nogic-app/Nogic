import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { CatalogModel } from "@/data/modelSuggestions.ts";

interface ModelCardProps {
  model: CatalogModel;
  isInstalled: boolean;
  isPulling: boolean;
  progress: number;
  isCancelling: boolean;
  onDownload: (
    model: CatalogModel,
  ) => Promise<{ success: boolean; cancelled?: boolean; error?: string }>;
  onCancel: (modelName: string) => void;
  onUse: (model: CatalogModel) => void;
}

export function ModelCard({
  model,
  isInstalled,
  isPulling,
  progress,
  isCancelling,
  onDownload,
  onCancel,
  onUse,
}: ModelCardProps) {
  const { t } = useTranslation();
  const [isDownloading, setIsDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const isWhisperModel = model.types.includes("whisper");
  const isBusy = isPulling || isDownloading;

  const download = async () => {
    setIsDownloading(true);
    setDownloadError(null);
    try {
      const result = await onDownload(model);
      if (result.success) onUse(model);
      else if (!result.cancelled) {
        setDownloadError(result.error || t("settings.modelDownloadFailed"));
      }
    } catch (error) {
      console.error(`Could not download ${model.name}.`, error);
      setDownloadError(
        error instanceof Error ? error.message : t("settings.modelDownloadFailed"),
      );
    } finally {
      setIsDownloading(false);
    }
  };

  return (
    <article className="mb-2 flex items-center justify-between gap-4 rounded-xl border border-[var(--border)] bg-[var(--bg-muted)] p-3">
      <div className="min-w-0">
        <p className="truncate font-mono text-sm text-[var(--text-primary)]">
          {model.name}
        </p>
        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-meta text-[var(--text-secondary)]">
          <span>{t("settings.modelSize")}: {model.size}</span>
          <span>{t("settings.vram")}: {model.vram}</span>
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {model.types.map((type) => (
            <span
              key={type}
              className="rounded-full border border-[var(--border)] px-2 py-0.5 text-meta text-[var(--text-secondary)]"
            >
              {t(`settings.modelType.${type}`)}
            </span>
          ))}
        </div>
        {isWhisperModel ? (
          <p className="mt-2 text-meta text-[var(--text-tertiary)]">
            {t("settings.whisperHuggingFaceNote")}
          </p>
        ) : null}
        {downloadError ? (
          <p role="alert" className="mt-2 text-meta text-[var(--danger)]">
            {t("settings.modelDownloadFailed")}
          </p>
        ) : null}
      </div>
      <div className="flex shrink-0 items-center gap-3">
        <span className="inline-flex items-center gap-1.5 text-meta text-[var(--text-secondary)]">
          <span
            aria-hidden="true"
            className={`h-2 w-2 rounded-full ${
              isInstalled
                ? "bg-[var(--accent)]"
                : "bg-[var(--warning)]"
            }`}
          />
          {t(isInstalled ? "settings.installed" : "settings.notInstalled")}
        </span>
        {isBusy ? (
          <div className="flex items-center gap-3">
            <div className="flex w-32 flex-col items-end">
              <span className="text-[10px] text-[var(--text-secondary)]">
                {t("settings.modelDownloadingProgress", { progress })}
              </span>
              <div
                role="progressbar"
                aria-label={t("settings.modelDownloadingProgress", { progress })}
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
              disabled={isCancelling}
              onClick={() => onCancel(model.name)}
              className="rounded-lg border border-[var(--danger)] px-3 py-1.5 text-xs font-medium text-[var(--danger)] transition-colors hover:bg-[var(--danger)] hover:text-white disabled:cursor-wait disabled:opacity-60"
            >
              {isCancelling ? t("settings.cancelling") : t("settings.cancel")}
            </button>
          </div>
        ) : isInstalled ? (
          <button
            type="button"
            onClick={() => onUse(model)}
            className="rounded-md bg-[var(--fill)] px-3 py-1.5 text-sm text-white hover:opacity-90"
          >
            {t("settings.useModel")}
          </button>
        ) : (
          <button
            type="button"
            onClick={() => void download()}
            className="rounded-md border border-[var(--border)] bg-[var(--bg)] px-3 py-1.5 text-sm text-[var(--text-primary)] hover:bg-[var(--bg-elevated)]"
          >
            {t("settings.download")}
          </button>
        )}
      </div>
    </article>
  );
}
