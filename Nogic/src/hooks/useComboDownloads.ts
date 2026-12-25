import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { ComboPreset } from "@/data/combos.ts";
import type { ComboModelProgress } from "@/components/ComboDownloadDialog.tsx";
import { useModelRequests } from "@/hooks/useModelRequests.ts";
import { isWhisperModelName } from "@/modelSettingsUtils.ts";
import { isRecord } from "@/sidecarRequest.ts";

type ModelRequest = ReturnType<typeof useModelRequests>["request"];

interface UseComboDownloadsProps {
  selectedCombo: ComboPreset | null;
  missingModels: string[];
  unavailableModels: string[];
  request: ModelRequest;
  refresh: () => Promise<void>;
  setMissingModels: (models: string[]) => void;
  setUnavailableModels: (update: (current: string[]) => string[]) => void;
  setError: (error: string | null) => void;
  onDownloaded: (combo: ComboPreset) => Promise<void>;
}

export function useComboDownloads({
  selectedCombo,
  missingModels,
  unavailableModels,
  request,
  refresh,
  setMissingModels,
  setUnavailableModels,
  setError,
  onDownloaded,
}: UseComboDownloadsProps) {
  const { t } = useTranslation();
  const [progress, setProgress] = useState<Record<string, ComboModelProgress>>({});
  const [isDownloading, setIsDownloading] = useState(false);

  const downloadModels = async () => {
    if (!selectedCombo || isDownloading || !missingModels.length) return;
    const queuedModels = missingModels.filter(
      (model) => !unavailableModels.includes(model),
    );
    if (!queuedModels.length) return;
    setIsDownloading(true);
    setError(null);
    const failed: string[] = [];
    let nextIndex = 0;
    const downloadOne = async () => {
      while (nextIndex < queuedModels.length) {
        const model = queuedModels[nextIndex];
        nextIndex += 1;
        const whisper = isWhisperModelName(model);
        const requestId = `combo:${crypto.randomUUID()}`;
        setProgress((current) => ({
          ...current,
          [model]: { status: t("settings.combos.startingDownload"), percent: null },
        }));
        try {
          const result = await request(
            whisper ? "download_whisper_model" : "pull_model",
            { model_name: model },
            (status) => {
              const percent = /(\d+(?:\.\d+)?)%/.exec(status);
              setProgress((current) => ({
                ...current,
                [model]: {
                  status,
                  percent: percent ? Number(percent[1]) : null,
                },
              }));
            },
            requestId,
          );
          if (!isRecord(result) || result.success !== true) {
            const detail =
              isRecord(result) && typeof result.error === "string"
                ? result.error
                : t("settings.combos.downloadFailed", { model });
            failed.push(model);
            if (/not found|manifest|unknown model|does not exist/i.test(detail)) {
              setUnavailableModels((current) => [...new Set([...current, model])]);
            }
            setProgress((current) => ({
              ...current,
              [model]: { status: detail, percent: null },
            }));
            continue;
          }
          setProgress((current) => ({
            ...current,
            [model]: { status: t("settings.combos.downloadComplete"), percent: 100 },
          }));
        } catch (error) {
          failed.push(model);
          const detail = error instanceof Error ? error.message : String(error);
          if (/not found|manifest|unknown model|does not exist/i.test(detail)) {
            setUnavailableModels((current) => [...new Set([...current, model])]);
          }
          setProgress((current) => ({
            ...current,
            [model]: { status: detail, percent: null },
          }));
          console.error(`Could not download combo model ${model}.`, error);
        }
      }
    };
    try {
      await Promise.all(
        Array.from({ length: Math.min(2, queuedModels.length) }, downloadOne),
      );
      await refresh();
      if (failed.length) {
        setMissingModels(failed);
        setError(t("settings.combos.downloadFailures", { count: failed.length }));
        return;
      }
      await onDownloaded(selectedCombo);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      console.error("Could not refresh models after the combo download.", error);
      setError(message);
    } finally {
      setIsDownloading(false);
    }
  };

  return {
    progress,
    isDownloading,
    downloadModels,
    clearProgress: () => setProgress({}),
  };
}
