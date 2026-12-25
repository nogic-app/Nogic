import type { useModelRequests } from "@/hooks/useModelRequests.ts";
import { parseInstalledModelNames } from "@/modelSettingsUtils.ts";

type ModelStatus = "checking" | "running" | "offline";
type ModelRequest = ReturnType<typeof useModelRequests>["request"];

interface ModelRefreshSetters {
  setIsRefreshing: (refreshing: boolean) => void;
  setStatus: (status: ModelStatus) => void;
  setError: (error: string | null) => void;
  setInstalledModels: (models: string[]) => void;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function errorMessage(reason: unknown, fallback: string): string {
  if (reason instanceof Error) return reason.message;
  return typeof reason === "string" ? reason : fallback;
}

export async function refreshModelSettings(
  request: ModelRequest,
  {
    setIsRefreshing,
    setStatus,
    setError,
    setInstalledModels,
  }: ModelRefreshSetters,
): Promise<void> {
  setIsRefreshing(true);
  setStatus("checking");
  setError(null);
  try {
    let statusResult = await Promise.allSettled([
      request("get_ollama_status"),
    ]).then(([result]) => result);
    for (let retry = 0; retry < 3; retry += 1) {
      if (
        statusResult.status !== "fulfilled" ||
        !isRecord(statusResult.value) ||
        statusResult.value.status !== "offline"
      ) {
        break;
      }
      await new Promise((resolve) => window.setTimeout(resolve, 2000));
      statusResult = await Promise.allSettled([
        request("get_ollama_status"),
      ]).then(([result]) => result);
    }

    const errors: string[] = [];
    let isOffline = false;
    if (statusResult.status === "fulfilled" && isRecord(statusResult.value)) {
      const receivedStatus = statusResult.value.status;
      if (
        receivedStatus === "active" ||
        receivedStatus === "sleeping" ||
        receivedStatus === "offline" ||
        receivedStatus === "running"
      ) {
        setStatus(receivedStatus === "offline" ? "offline" : "running");
        isOffline = receivedStatus === "offline";
      } else {
        isOffline = true;
        setStatus("offline");
        errors.push("The sidecar returned an invalid Ollama status.");
      }
    } else {
      isOffline = true;
      setStatus("offline");
      errors.push(
        statusResult.status === "rejected"
          ? errorMessage(
              statusResult.reason,
              "Could not read the Ollama status.",
            )
          : "The sidecar returned an invalid Ollama status.",
      );
    }

    const whisperResult = await Promise.allSettled([
      request("get_whisper_models"),
    ]).then(([result]) => result);
    const whisperModels =
      whisperResult.status === "fulfilled" &&
      Array.isArray(whisperResult.value) &&
      whisperResult.value.every((model: unknown) => typeof model === "string")
        ? whisperResult.value
        : [];

    if (isOffline) {
      setInstalledModels(whisperModels);
    } else {
      const modelsResult = await Promise.allSettled([
        request("get_installed_models"),
      ]).then(([result]) => result);
      const installedModelNames =
        modelsResult.status === "fulfilled"
          ? parseInstalledModelNames(modelsResult.value)
          : null;
      if (installedModelNames !== null) {
        setInstalledModels([...installedModelNames, ...whisperModels]);
      } else {
        isOffline = true;
        setStatus("offline");
        setInstalledModels(whisperModels);
        errors.push(
          modelsResult.status === "rejected"
            ? errorMessage(
                modelsResult.reason,
                "Could not read installed models.",
              )
            : "The sidecar returned an invalid installed-model list.",
        );
      }
    }

    if (isOffline) setInstalledModels(whisperModels);
    if (errors.length > 0) {
      console.error("Failed to refresh model settings.", errors);
      setError(errors.join(" "));
    }
  } catch (error) {
    console.error("Failed to refresh model settings.", error);
    setStatus("offline");
    setInstalledModels([]);
    setError(
      error instanceof Error
        ? error.message
        : "The model service returned an unexpected error.",
    );
  } finally {
    setIsRefreshing(false);
  }
}
