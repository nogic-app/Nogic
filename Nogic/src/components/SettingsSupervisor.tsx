import { AlertTriangle, Grid3X3 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { ErrorSurface } from "@/components/ErrorSurface.tsx";
import { useLoadedModels } from "@/hooks/useLoadedModels.ts";
import { useModelCapabilities } from "@/modelCapabilities.ts";
import { MODEL_CATALOG } from "@/modelCatalog.ts";
import { SUGGESTIONS } from "@/data/modelSuggestions.ts";
import { SettingsSupervisorSuggestions } from "@/components/SettingsSupervisorSuggestions.tsx";
import type { ErrorPayload } from "@/types/errors.ts";

interface SettingsSupervisorProps {
  activeModel: string | null;
  installedModels: string[];
  isRefreshing: boolean;
  status: "checking" | "running" | "offline";
  vramGb: number | null;
  modelError: ErrorPayload | null;
  pullingModel: string | null;
  pullStatus: string;
  isCancelling: boolean;
  onUnloadModel: (model: string) => void;
  onUseSuggestion: (model: string) => void;
  onOpenModelCatalog: () => void;
  onOpenSupervisorModal: () => void;
  onCancelPull: () => void;
  onRetryModels: () => void;
}

const NETWORK_ERROR: ErrorPayload = {
  bucket: "network",
  message: "The Nogic engine isn't running. Click Retry.",
  action: { kind: "retry", label: "Retry" },
};

const SUGGESTED_MODELS = SUGGESTIONS.supervisor;
const REQUIRED_CAPABILITIES = ["vision", "tools", "thinking"] as const;

export function SettingsSupervisor({
  activeModel,
  installedModels,
  isRefreshing,
  status,
  vramGb,
  modelError,
  pullingModel,
  pullStatus,
  isCancelling,
  onUnloadModel,
  onUseSuggestion,
  onOpenModelCatalog,
  onOpenSupervisorModal,
  onCancelPull,
  onRetryModels,
}: SettingsSupervisorProps) {
  const { t } = useTranslation();
  const loadedModels = useLoadedModels();
  const safeActiveModel = typeof activeModel === "string" ? activeModel : "";
  const selectedModel = safeActiveModel.trim() || null;
  const safeInstalledModels = Array.isArray(installedModels)
    ? installedModels.filter((model): model is string => typeof model === "string")
    : [];
  const reportedCapabilities = useModelCapabilities(selectedModel ?? "");
  const catalogEntry = MODEL_CATALOG.find((model) => model.name === selectedModel);
  const suggestedActive = SUGGESTED_MODELS.find(
    (model) => model.name === selectedModel,
  );
  const capabilities =
    reportedCapabilities ??
    suggestedActive?.capabilities.map((value) => value.toLowerCase()) ??
    catalogEntry?.capabilities ??
    [];
  const activeSize =
    suggestedActive?.size ?? catalogEntry?.sizeLabel.replace(/^~/, "") ?? "—";
  const capabilitiesKnown =
    reportedCapabilities !== null || Boolean(suggestedActive || catalogEntry);
  const missingCapabilities = capabilitiesKnown
    ? REQUIRED_CAPABILITIES.filter(
        (capability) => !capabilities.includes(capability),
      )
    : [];

  return (
    <section className="space-y-4">
      {modelError ? (
        <ErrorSurface payload={modelError} onRetry={onRetryModels} />
      ) : status === "offline" ? (
        <ErrorSurface payload={NETWORK_ERROR} onRetry={onRetryModels} />
      ) : null}
      {selectedModel && missingCapabilities.length > 0 ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-[var(--warning)] bg-[var(--warning-bg)] px-3 py-2.5 text-sm text-[var(--warning)]"
        >
          <AlertTriangle
            size={16}
            className="mt-0.5 shrink-0"
            aria-hidden="true"
          />
          <span>
            {t("settings.capabilityWarning", {
              missing: missingCapabilities
                .map((capability) => t(`settings.${capability}`))
                .join(", "),
            })}
          </span>
        </div>
      ) : null}

      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-title font-semibold text-[var(--text-primary)]">
              {t("settings.supervisorTitle")}
            </h2>
            <span className="bg-[var(--accent-subtle)] text-[var(--accent)] text-[10px] font-semibold uppercase px-1.5 py-0.5 rounded ml-2">
              {t("settings.required")}
            </span>
            <span
              className={`inline-flex items-center gap-2 rounded-full px-2.5 py-1 text-meta ${
                status === "running"
                  ? "bg-[var(--accent-subtle)] text-[var(--accent)]"
                  : status === "offline"
                    ? "bg-[var(--bg-muted)] text-[var(--danger)]"
                    : "bg-[var(--bg-muted)] text-[var(--text-secondary)]"
              }`}
              aria-live="polite"
            >
              <span
                aria-hidden="true"
                className={`h-2 w-2 rounded-full ${
                  status === "running"
                    ? "bg-[var(--accent)]"
                    : status === "offline"
                      ? "bg-[var(--danger)]"
                      : "bg-[var(--text-tertiary)]"
                }`}
              />
              {status === "checking"
                ? t("settings.checking")
                : status === "running"
                  ? t("settings.running")
                  : t("settings.offline")}
            </span>
          </div>
          <p className="mt-1 max-w-3xl text-sm text-[var(--text-secondary)]">
            {t("settings.supervisorDescription")}
          </p>
        </div>
      </header>

      <SettingsSupervisorSuggestions
        activeModel={selectedModel}
        activeModelCapabilities={capabilities}
        activeModelSize={activeSize}
        loadedModels={loadedModels}
        installedModels={safeInstalledModels}
        isRefreshing={isRefreshing}
        status={status}
        vramGb={vramGb}
        pullingModel={pullingModel}
        pullStatus={pullStatus}
        isCancelling={isCancelling}
        onUseSuggestion={onUseSuggestion}
        onUnloadModel={onUnloadModel}
        onCancelPull={onCancelPull}
        onOpenSupervisorModal={onOpenSupervisorModal}
      />
      <button
        type="button"
        onClick={onOpenModelCatalog}
        className="flex items-center gap-1 text-sm text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
      >
        <Grid3X3 className="h-4 w-4" aria-hidden="true" />
        {t("settings.browseAllModels")}
      </button>
    </section>
  );
}
