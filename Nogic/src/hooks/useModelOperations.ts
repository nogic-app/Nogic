import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { OllamaOfflineError } from "@/hooks/useModelRequests.ts";
import { isRecord, isWhisperModelName } from "@/modelSettingsUtils.ts";
import type { CatalogModel } from "@/data/modelSuggestions.ts";

type ModelRequest = (
  action: string,
  fields?: Record<string, string>,
  onProgress?: (progress: string) => void,
  requestId?: string,
) => Promise<unknown>;

interface ModelOperationsInput {
  request: ModelRequest;
  refresh: () => Promise<void>;
  installedModels: string[];
  status: "checking" | "running" | "offline";
  selectedModel: string;
  setActiveModel: (model: string | null) => void;
  setError: (error: string | null) => void;
}

export interface PullResult {
  success: boolean;
  cancelled?: boolean;
  error?: string;
}

/**
 * Pull/download, cancel, unload, and remove flows for the Models settings tab.
 * Progress state stays here so the page reads as layout only.
 */
export function useModelOperations({
  request,
  refresh,
  installedModels,
  status,
  selectedModel,
  setActiveModel,
  setError,
}: ModelOperationsInput) {
  const { t } = useTranslation();
  const pullRequestId = useRef<string | null>(null);
  const [pullingModel, setPullingModel] = useState<string | null>(null);
  const [pullStatus, setPullStatus] = useState("");
  const [isCancelling, setIsCancelling] = useState(false);
  const [actionToast, setActionToast] = useState<string | null>(null);
  const [removingModel, setRemovingModel] = useState<string | null>(null);

  const handlePull = async (
    modelName: string,
    onProgress?: (status: string) => void,
  ): Promise<PullResult> => {
    const isWhisper = isWhisperModelName(modelName);
    const id = `${isWhisper ? "whisper" : "pull"}:${crypto.randomUUID()}`;
    pullRequestId.current = id;
    setPullingModel(modelName);
    setPullStatus(
      isWhisper
        ? t("settings.whisperDownloadStarting")
        : "Waiting for Ollama…",
    );
    setError(null);
    try {
      const result = await request(
        isWhisper ? "download_whisper_model" : "pull_model",
        { model_name: modelName },
        (progressStatus) => {
          setPullStatus(progressStatus);
          onProgress?.(progressStatus);
        },
        id,
      );
      if (!isRecord(result) || typeof result.success !== "boolean") {
        throw new Error("The sidecar returned an invalid model-pull response.");
      }
      if (result.success) {
        await refresh();
        return { success: true };
      } else if (result.cancelled !== true) {
        throw new Error(
          typeof result.error === "string" && result.error
            ? result.error
            : isWhisper
              ? `Could not download Whisper ${modelName}.`
              : `Ollama could not pull ${modelName}.`,
        );
      }
      return { success: false, cancelled: true };
    } catch (reason) {
      const detail = reason instanceof Error ? reason.message : String(reason);
      console.error(`Failed to download model ${modelName}.`, reason);
      if (reason instanceof OllamaOfflineError) {
        setActionToast(t("settings.ollamaOfflineToast"));
        window.setTimeout(() => setActionToast(null), 5000);
      } else {
        setError(detail);
      }
      return { success: false, error: detail };
    } finally {
      pullRequestId.current = null;
      setPullingModel(null);
      setPullStatus("");
      setIsCancelling(false);
    }
  };

  const handleUseSuggestion = async (modelName: string) => {
    if (installedModels.includes(modelName)) {
      setActiveModel(modelName);
      return;
    }
    if (status !== "running" || pullingModel !== null) return;
    if ((await handlePull(modelName)).success) setActiveModel(modelName);
  };

  const handleCancelPull = async () => {
    const activeRequestId = pullRequestId.current;
    if (!activeRequestId) return;
    setIsCancelling(true);
    try {
      const result = await request("cancel_pull", {
        pull_request_id: activeRequestId,
      });
      if (!isRecord(result) || result.success !== true) {
        throw new Error("The model pull is no longer active.");
      }
      setPullStatus("Cancelling…");
    } catch (reason) {
      const detail = reason instanceof Error ? reason.message : String(reason);
      console.error("Failed to cancel the model pull.", reason);
      setError(detail);
      setIsCancelling(false);
    }
  };

  const handleUnloadModel = async (modelName: string) => {
    setError(null);
    try {
      const result = await request("unload_model", { model_name: modelName });
      if (!isRecord(result) || result.success !== true) {
        throw new Error(`Ollama could not unload ${modelName}.`);
      }
      setActionToast("Model unloaded from VRAM.");
      window.setTimeout(() => setActionToast(null), 4000);
    } catch (reason) {
      const detail = reason instanceof Error ? reason.message : String(reason);
      console.error(`Failed to unload ${modelName}.`, reason);
      setError(detail);
    }
  };

  const handleRemoveModel = async (modelName: string) => {
    setRemovingModel(modelName);
    setError(null);
    const isWhisper = isWhisperModelName(modelName);
    try {
      const result = await request(
        isWhisper ? "delete_whisper_model" : "delete_model",
        { model_name: modelName },
      );
      if (!isRecord(result) || result.success !== true) {
        throw new Error(`Could not remove ${modelName}.`);
      }
      if (selectedModel === modelName) setActiveModel(null);
      await refresh();
    } catch (reason) {
      const detail = reason instanceof Error ? reason.message : String(reason);
      console.error(`Failed to remove ${modelName}.`, reason);
      setError(detail);
    } finally {
      setRemovingModel(null);
    }
  };

  const downloadCatalogModel = async (
    model: CatalogModel,
    onProgress: (status: string) => void,
  ): Promise<PullResult> => {
    if (pullingModel !== null) return { success: false };
    return handlePull(model.name, onProgress);
  };

  return {
    pullingModel,
    pullStatus,
    isCancelling,
    actionToast,
    removingModel,
    handlePull,
    handleUseSuggestion,
    handleCancelPull,
    handleUnloadModel,
    handleRemoveModel,
    downloadCatalogModel,
  };
}
