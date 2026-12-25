import { useEffect, useState } from "react";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { isRecord, requestSidecar } from "@/sidecarRequest.ts";

type TierLabel = "Basic" | "Standard" | "Enhanced";

interface ModelQualityStatus {
  tierLabel: TierLabel;
  supervisorModel: string | null;
}

interface WorkerSummary {
  model: string | null;
  installed: boolean;
}

interface CapabilitiesSummary {
  tier_label: TierLabel;
  workers: { supervisor: WorkerSummary };
}

type OllamaStatus = "active" | "sleeping" | "offline";

let cachedStatus: ModelQualityStatus | null = null;

function isCapabilitiesSummary(value: unknown): value is CapabilitiesSummary {
  if (!isRecord(value) || !isRecord(value.workers)) return false;
  const supervisor = value.workers.supervisor;
  return (
    (value.tier_label === "Basic" ||
      value.tier_label === "Standard" ||
      value.tier_label === "Enhanced") &&
    isRecord(supervisor) &&
    (typeof supervisor.model === "string" || supervisor.model === null) &&
    typeof supervisor.installed === "boolean"
  );
}

function isOllamaStatus(
  value: unknown,
): value is { status: OllamaStatus } {
  return (
    isRecord(value) &&
    (value.status === "active" ||
      value.status === "sleeping" ||
      value.status === "offline")
  );
}

export function useModelQualityStatus(isStreaming: boolean) {
  const {
    activeModel,
    worker_architect_model,
    worker_judge_model,
    worker_librarian_model,
    worker_router_model,
    worker_scout_model,
    worker_scribe_model,
  } = useSettings();
  const [status, setStatus] = useState<ModelQualityStatus | null>(cachedStatus);
  const [loading, setLoading] = useState(cachedStatus === null);
  const [ollamaStatus, setOllamaStatus] = useState<OllamaStatus>("offline");

  useEffect(() => {
    let cancelled = false;
    if (isStreaming) setOllamaStatus("active");
    const refresh = async () => {
      if (isStreaming) {
        if (!cancelled) setLoading(false);
        return;
      }
      try {
        const hasActiveModel =
          typeof activeModel === "string" && activeModel.trim().length > 0;
        const capabilitiesRequest = hasActiveModel
          ? requestSidecar("get_model_capabilities", {}, isCapabilitiesSummary)
          : Promise.resolve(null);
        const [ollamaResult, capabilitiesResult] = await Promise.allSettled([
          requestSidecar(
            "get_ollama_status",
            hasActiveModel ? { model_name: activeModel } : {},
            isOllamaStatus,
          ),
          capabilitiesRequest,
        ]);
        const online =
          ollamaResult.status === "fulfilled" &&
          ollamaResult.value.status !== "offline";
        if (!cancelled && ollamaResult.status === "fulfilled") {
          setOllamaStatus(ollamaResult.value.status);
        } else if (!cancelled) {
          setOllamaStatus(isStreaming ? "active" : "offline");
        }

        if (ollamaResult.status === "rejected") {
          console.error("Could not check the Ollama connection for the header.", ollamaResult.reason);
        }

        if (!hasActiveModel) {
          if (cancelled) return;
          setStatus(null);
          return;
        }

        if (
          capabilitiesResult.status === "fulfilled" &&
          capabilitiesResult.value !== null
        ) {
          const { tier_label, workers } = capabilitiesResult.value;
          if (online || cachedStatus === null) {
            cachedStatus = {
              tierLabel: tier_label,
              supervisorModel:
                workers.supervisor.installed && workers.supervisor.model
                  ? workers.supervisor.model
                  : null,
            };
          }
        } else if (capabilitiesResult.status === "rejected") {
          console.error(
            "Could not read the quality tier for the header.",
            capabilitiesResult.reason,
          );
        }

        if (cancelled) return;
        setStatus(
          capabilitiesResult.status === "fulfilled" || !online
            ? cachedStatus
            : null,
        );
      } catch (error) {
        console.error("Could not refresh model quality status.", error);
        if (!cancelled) {
          setStatus(cachedStatus);
          setOllamaStatus(isStreaming ? "active" : "offline");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    const refreshOnChatDone = () => void refresh();
    void refresh();
    const interval = window.setInterval(() => void refresh(), 60_000);
    window.addEventListener("nogic:chat-done", refreshOnChatDone);
    return () => {
      cancelled = true;
      window.clearInterval(interval);
      window.removeEventListener("nogic:chat-done", refreshOnChatDone);
    };
  }, [
    activeModel,
    worker_architect_model,
    worker_judge_model,
    worker_librarian_model,
    worker_router_model,
    worker_scout_model,
    worker_scribe_model,
    isStreaming,
  ]);

  return { status, loading, ollamaStatus };
}
