import { useCallback, useEffect, useState } from "react";
import { ask } from "@tauri-apps/plugin-dialog";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { useHardwareInfo } from "@/hooks/useHardwareInfo";
import { useModelRequests } from "@/hooks/useModelRequests";
import { useTranslation } from "react-i18next";
import { normalizeErrorPayload } from "@/types/errors.ts";
import { ModelBehaviorSettings } from "./ModelBehaviorSettings.tsx";
import { SettingsHardwareCard } from "./SettingsHardwareCard.tsx";
import { SettingsSupervisor } from "./SettingsSupervisor.tsx";
import { SettingsWorkerModels } from "./SettingsWorkerModels.tsx";
import { SettingsModelsCatalogs } from "./SettingsModelsCatalogs.tsx";
import { useModelOperations } from "@/hooks/useModelOperations.ts";
import { refreshModelSettings } from "@/hooks/settingsModelRefresh.ts";
import { type WorkerType } from "@/data/modelSuggestions.ts";
import type { WorkerModelSettingKey } from "@/contexts/settingsSchema.ts";
import type { ModelCatalogDefaultFilter } from "@/components/ModelSelectionModal.tsx";
import { QualityModeCard, type ModelCapabilities } from "@/components/QualityModeCard.tsx";
import { CombosModal } from "@/components/CombosModal.tsx";
import { ComboDownloadDialog } from "@/components/ComboDownloadDialog.tsx";
import { useComboActions } from "@/hooks/useComboActions.ts";
import { detectHardwareTier } from "@/utils/combos.ts";
import type { ComboPreset } from "@/data/combos.ts";
import { isRecord } from "@/sidecarRequest.ts";
import { parseInstalledModelNames } from "@/modelSettingsUtils.ts";

const WORKER_MODEL_KEYS: Record<WorkerType, WorkerModelSettingKey> = {
  router: "worker_router_model",
  librarian: "worker_librarian_model",
  architect: "worker_architect_model",
  judge: "worker_judge_model",
  scout: "worker_scout_model",
  scribe: "worker_scribe_model",
};

export function SettingsModels() {
  const { t } = useTranslation();
  const {
    activeModel,
    setActiveModel,
    setWorkerModel,
    worker_architect_model,
    worker_judge_model,
    worker_router_model,
    worker_scout_model,
  } = useSettings();
  const safeActiveModel = typeof activeModel === "string" ? activeModel : "";
  const selectedModel = safeActiveModel.trim();
  const [status, setStatus] = useState<"checking" | "running" | "offline">("checking");
  const [installedModels, setInstalledModels] = useState<string[]>([]);
  const safeInstalledModels = parseInstalledModelNames(installedModels) ?? [];
  const installedNames = new Set(
    (safeInstalledModels || []).map((model) => model.toLowerCase().trim()),
  );
  const catalogInstalledModels = Array.from(installedNames);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isSupervisorModalOpen, setIsSupervisorModalOpen] = useState(false);
  const [capabilities, setCapabilities] = useState<ModelCapabilities | null>(null);
  const [isCombosModalOpen, setIsCombosModalOpen] = useState(false);
  const [supervisorDefaultFilter, setSupervisorDefaultFilter] =
    useState<ModelCatalogDefaultFilter>("all");
  const [activeWorkerType, setActiveWorkerType] = useState<WorkerType | null>(null);
  const { info: hardwareInfo, loading: hardwareLoading, error: hardwareError, refresh: refreshHardware } = useHardwareInfo();
  const modelError = error ? normalizeErrorPayload(error) : null;
  const onConnectionError = useCallback((message: string) => {
    setStatus("offline");
    setInstalledModels([]);
    setError(message);
  }, []);
  const { listenerReady, request } = useModelRequests(onConnectionError);

  const refresh = useCallback(async () => {
    await refreshModelSettings(request, {
      setIsRefreshing,
      setStatus,
      setError,
      setInstalledModels,
    });
  }, [request]);

  const refreshCapabilities = useCallback(async () => {
    if (!selectedModel) {
      setCapabilities(null);
      return;
    }

    try {
      const value = await request("get_model_capabilities");
      if (!isRecord(value) || typeof value.tier !== "number") {
        throw new Error("The sidecar returned invalid model capabilities.");
      }
      setCapabilities(value as unknown as ModelCapabilities);
    } catch (error) {
      console.error("Could not refresh model capabilities.", error);
    }
  }, [request, selectedModel]);

  useEffect(() => {
    if (listenerReady) void refresh();
  }, [listenerReady, refresh]);

  useEffect(() => {
    if (!listenerReady) return;
    void refreshCapabilities();
  }, [
    listenerReady,
    refreshCapabilities,
    selectedModel,
    worker_architect_model,
    worker_judge_model,
    worker_router_model,
    worker_scout_model,
  ]);

  const {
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
  } = useModelOperations({
    request,
    refresh,
    installedModels: safeInstalledModels,
    status,
    selectedModel,
    setActiveModel,
    setError,
  });

  const {
    currentWorkers,
    selectedCombo,
    modalMissing,
    unavailableModels,
    progress,
    isDownloading,
    isApplying,
    dialogError,
    toast,
    warning,
    chooseCombo,
    downloadModels,
    applyAvailableModels,
    closeDialog,
    continueAnyway,
  } = useComboActions({
    installedModels: safeInstalledModels,
    tier: detectHardwareTier(hardwareInfo?.vram_gb ?? null),
    vramGb: hardwareInfo?.vram_gb ?? null,
    request,
    refresh,
    refreshCapabilities,
  });

  const handleApplyCombo = (combo: ComboPreset) => {
    setIsCombosModalOpen(false);
    chooseCombo(combo);
  };

  const openModelCatalog = (workerType: WorkerType) => {
    setActiveWorkerType(workerType);
    setIsModalOpen(true);
  };

  const closeModelCatalog = () => {
    setIsModalOpen(false);
    setActiveWorkerType(null);
  };

  const openSupervisorCatalog = (defaultFilter: ModelCatalogDefaultFilter) => {
    setSupervisorDefaultFilter(defaultFilter);
    setIsSupervisorModalOpen(true);
  };

  const selectCatalogModel = (model: string) => {
    if (activeWorkerType) {
      setWorkerModel(WORKER_MODEL_KEYS[activeWorkerType], model);
    }
    closeModelCatalog();
  };

  return (
    <div className="min-w-0 space-y-4 overflow-x-hidden">
      <SettingsHardwareCard
        hardwareInfo={hardwareInfo}
        hardwareLoading={hardwareLoading}
        hardwareError={hardwareError}
        onRefreshHardware={refreshHardware}
      />

      <QualityModeCard
        capabilities={capabilities}
        hardwareLabel={
          hardwareInfo?.vram_gb
            ? `${hardwareInfo.vram_gb}GB VRAM detected`
            : "VRAM detection unavailable"
        }
        onOpenCombosModal={() => setIsCombosModalOpen(true)}
      />

      <details className="mt-8">
        <summary className="cursor-pointer text-sm text-[var(--text-secondary)] hover:text-[var(--text-primary)]">
          {t("settings.combos.manualConfig")}
        </summary>
        <div className="mt-4 space-y-4">
          <SettingsSupervisor
            activeModel={selectedModel || null}
            installedModels={catalogInstalledModels}
            isRefreshing={isRefreshing}
            status={status}
            vramGb={hardwareInfo?.vram_gb ?? null}
            modelError={modelError}
            pullingModel={pullingModel}
            pullStatus={pullStatus}
            isCancelling={isCancelling}
            onUnloadModel={(model) => void handleUnloadModel(model)}
            onUseSuggestion={(model) => void handleUseSuggestion(model)}
            onOpenModelCatalog={() => openSupervisorCatalog("all")}
            onOpenSupervisorModal={() => openSupervisorCatalog("supervisor")}
            onCancelPull={() => void handleCancelPull()}
            onRetryModels={() => void refresh()}
          />

          <SettingsWorkerModels
            installedModels={safeInstalledModels}
            isRefreshing={isRefreshing}
            status={status}
            pullingModel={pullingModel}
            pullStatus={pullStatus}
            isCancelling={isCancelling}
            removingModel={removingModel}
            onOpenModal={openModelCatalog}
            onPull={(model) => void handlePull(model)}
            onCancel={() => void handleCancelPull()}
            onRemove={async (model) => {
              const confirmed = await ask(
                t("settings.confirmRemoveModel", { model }),
                { title: t("settings.models"), kind: "warning" },
              );
              if (confirmed) await handleRemoveModel(model);
            }}
          />
        </div>
      </details>

      <ModelBehaviorSettings />

      <SettingsModelsCatalogs
        isWorkerOpen={isModalOpen}
        workerType={activeWorkerType}
        isSupervisorOpen={isSupervisorModalOpen}
        supervisorDefaultFilter={supervisorDefaultFilter}
        installedModels={safeInstalledModels}
        isCancelling={isCancelling}
        onDownload={downloadCatalogModel}
        onCancel={() => void handleCancelPull()}
        onCloseWorker={closeModelCatalog}
        onCloseSupervisor={() => setIsSupervisorModalOpen(false)}
        onSelectWorker={selectCatalogModel}
        onSelectSupervisor={(model) => {
          setActiveModel(model);
          setIsSupervisorModalOpen(false);
        }}
      />

      <CombosModal
        isOpen={isCombosModalOpen}
        onClose={() => setIsCombosModalOpen(false)}
        onApplyCombo={handleApplyCombo}
        currentWorkers={currentWorkers}
        installedModels={safeInstalledModels}
        unavailableModels={unavailableModels}
        isApplying={isApplying || isDownloading}
      />

      {selectedCombo ? (
        <ComboDownloadDialog
          combo={selectedCombo}
          missing={modalMissing}
          unavailableModels={unavailableModels}
          progress={progress}
          warning={warning}
          vramGb={hardwareInfo?.vram_gb ?? null}
          error={dialogError}
          isDownloading={isDownloading}
          isApplying={isApplying}
          onCancel={closeDialog}
          onDownload={() => void downloadModels()}
          onApplyAvailable={applyAvailableModels}
          onContinue={continueAnyway}
        />
      ) : null}

      {actionToast || toast ? (
        <div
          role="status"
          className="rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sec text-[var(--text-primary)]"
        >
          {actionToast ?? toast}
        </div>
      ) : null}
    </div>
  );
}
