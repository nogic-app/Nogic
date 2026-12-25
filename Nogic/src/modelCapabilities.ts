import { useEffect, useState } from "react";
import { isRecord, requestSidecar } from "@/sidecarRequest.ts";

interface ModelNotInstalledResponse {
  model: string;
  available: false;
  error: "not_installed";
  capabilities: string[];
  context_length: null;
}

interface OllamaOfflineResponse {
  error: "ollama_offline";
  message: string;
}

export function isCapabilityArray(value: unknown): value is string[] {
  return (
    Array.isArray(value) &&
    value.every((capability) => typeof capability === "string")
  );
}

export function isModelCapabilityResponse(
  value: unknown,
): value is string[] | ModelNotInstalledResponse | OllamaOfflineResponse {
  if (isCapabilityArray(value)) return true;
  if (!isRecord(value)) return false;
  if (value.error === "not_installed") {
    return (
      typeof value.model === "string" &&
      value.available === false &&
      Array.isArray(value.capabilities) &&
      value.capabilities.length === 0 &&
      value.context_length === null
    );
  }
  return value.error === "ollama_offline" && typeof value.message === "string";
}

/** Normalize Ollama's capability list for display and comparisons. */
export function parseCapabilities(value: unknown): string[] {
  if (!isCapabilityArray(value)) return [];
  return value
    .map((capability) => capability.trim().toLowerCase())
    .filter((capability) => capability.length > 0);
}

function hasKnownVisionModelName(model: string): boolean {
  const normalized = model.trim().toLowerCase();
  return ["vision", "llava", "gemma4", "qwen2-vl", "qwen2.5vl", "minicpm"].some(
    (marker) => normalized.includes(marker),
  );
}

function capabilitiesWithVisionFallback(
  model: string,
  capabilities: string[],
): string[] {
  if (capabilities.length > 0 || !hasKnownVisionModelName(model)) {
    return capabilities;
  }
  return ["vision"];
}

/**
 * Ask the sidecar which capabilities the active model reports. `null` means
 * the answer has not arrived (or Ollama could not be reached), so callers can
 * avoid claiming that a feature is unavailable before they know.
 */
export function useModelCapabilities(model: string): string[] | null {
  const [capabilities, setCapabilities] = useState<string[] | null>(null);

  useEffect(() => {
    let cancelled = false;
    setCapabilities(null);
    if (typeof model !== "string" || !model.trim()) return;

    void requestSidecar(
      "get_model_capabilities",
      { model_name: model },
      isModelCapabilityResponse,
      6000,
    )
      .then((value) => {
        if (!cancelled) {
          setCapabilities(isCapabilityArray(value)
            ? capabilitiesWithVisionFallback(model, parseCapabilities(value))
            : null);
        }
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        console.error("Could not read the model capabilities.", error);
        setCapabilities(null);
      });

    return () => {
      cancelled = true;
    };
  }, [model]);

  return capabilities;
}
