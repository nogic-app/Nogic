import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { type ComboPreset, type WorkerAssignment } from "@/data/combos.ts";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import type { WorkerModelSettingKey } from "@/contexts/settingsSchema.ts";
import { useModelRequests } from "@/hooks/useModelRequests.ts";
import { useComboDownloads } from "@/hooks/useComboDownloads.ts";
import { isRecord } from "@/sidecarRequest.ts";
import { getCombosForTier, getInstalledStatus } from "@/utils/combos.ts";
import type { HardwareTier } from "@/data/combos.ts";

type ModelRequest = ReturnType<typeof useModelRequests>["request"];

interface UseComboActionsProps {
  installedModels: string[];
  tier: HardwareTier;
  vramGb: number | null;
  request: ModelRequest;
  refresh: () => Promise<void>;
  refreshCapabilities: () => Promise<void>;
}

const WORKER_SETTING_KEYS: Record<
  Exclude<keyof WorkerAssignment, "supervisor">,
  WorkerModelSettingKey
> = {
  router: "worker_router_model",
  architect: "worker_architect_model",
  judge: "worker_judge_model",
  scout: "worker_scout_model",
  librarian: "worker_librarian_model",
  scribe: "worker_scribe_model",
};

function modelIsInstalled(model: string, installedModels: string[]): boolean {
  const installed = new Set(installedModels.map((name) => name.toLowerCase()));
  const normalized = model.toLowerCase().replace(/:latest$/, "");
  return installed.has(normalized) || installed.has(`${normalized}:latest`);
}

function modelNames(value: unknown, key: string): string[] {
  if (!Array.isArray(value)) return [];
  const names: string[] = [];
  for (const entry of value) {
    if (isRecord(entry) && typeof entry.model === "string") {
      names.push(entry.model);
    } else {
      console.error(`The sidecar returned an invalid ${key} entry.`, entry);
    }
  }
  return names;
}

export function useComboActions({
  installedModels,
  tier,
  vramGb,
  request,
  refresh,
  refreshCapabilities,
}: UseComboActionsProps) {
  const { t } = useTranslation();
  const {
    activeModel,
    worker_router_model,
    worker_architect_model,
    worker_judge_model,
    worker_scout_model,
    worker_librarian_model,
    worker_scribe_model,
    setActiveModel,
    setWorkerModel,
  } = useSettings();
  const currentWorkers: WorkerAssignment = useMemo(
    () => ({
      supervisor: activeModel,
      router: worker_router_model,
      architect: worker_architect_model,
      judge: worker_judge_model,
      scout: worker_scout_model,
      librarian: worker_librarian_model,
      scribe: worker_scribe_model,
    }),
    [
      activeModel,
      worker_architect_model,
      worker_judge_model,
      worker_librarian_model,
      worker_router_model,
      worker_scout_model,
      worker_scribe_model,
    ],
  );
  const [selectedCombo, setSelectedCombo] = useState<ComboPreset | null>(null);
  const [modalMissing, setModalMissing] = useState<string[]>([]);
  const [unavailableModels, setUnavailableModels] = useState<string[]>([]);
  const [isApplying, setIsApplying] = useState(false);
  const [dialogError, setDialogError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const combos = getCombosForTier(tier);
  const warning = Boolean(
    selectedCombo &&
      selectedCombo.tier !== "cpu" &&
      (vramGb === null || selectedCombo.maxParallelVramGb > vramGb),
  );

  const applyWorkers = async (
    combo: ComboPreset,
    workers: WorkerAssignment,
    successNotice?: string,
  ): Promise<void> => {
    setIsApplying(true);
    setDialogError(null);
    try {
      const result = await request("apply_combo", {
        combo: JSON.stringify({ ...combo, workers }),
      });
      if (!isRecord(result)) {
        throw new Error("The sidecar returned an invalid combo response.");
      }
      if (result.success === true) {
        setActiveModel(workers.supervisor);
        for (const [worker, key] of Object.entries(WORKER_SETTING_KEYS) as [
          Exclude<keyof WorkerAssignment, "supervisor">,
          WorkerModelSettingKey,
        ][]) {
          setWorkerModel(key, workers[worker] ?? "");
        }
        await refresh();
        await refreshCapabilities();
        setSelectedCombo(null);
        setToast(
          successNotice ?? t("settings.combos.applySuccess", { name: combo.name }),
        );
        window.setTimeout(() => setToast(null), 4500);
        return;
      }
      const missing = modelNames(result.missing_models, "missing model");
      if (missing.length) {
        setSelectedCombo({ ...combo, workers });
        setModalMissing(missing);
        return;
      }
      const unavailable = modelNames(result.unavailable_models, "unavailable model");
      if (unavailable.length) {
        setUnavailableModels((current) => [...new Set([...current, ...unavailable])]);
        setDialogError(t("settings.combos.modelUnavailable"));
        return;
      }
      const failed = modelNames(result.failed_models, "failed model");
      throw new Error(
        failed.length
          ? `${t("settings.combos.applyFailed")} ${failed.join(", ")}`
          : t("settings.combos.applyFailed"),
      );
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      console.error("Could not apply the worker combo.", error);
      setDialogError(message);
    } finally {
      setIsApplying(false);
    }
  };
  const { progress, isDownloading, downloadModels, clearProgress } = useComboDownloads({
    selectedCombo,
    missingModels: modalMissing,
    unavailableModels,
    request,
    refresh,
    setMissingModels: setModalMissing,
    setUnavailableModels,
    setError: setDialogError,
    onDownloaded: (combo) => applyWorkers(combo, combo.workers),
  });

  const chooseCombo = (combo: ComboPreset) => {
    const status = getInstalledStatus(combo, installedModels);
    if (
      status.missing.length ||
      (combo.tier !== "cpu" &&
        (vramGb === null || combo.maxParallelVramGb > vramGb))
    ) {
      setSelectedCombo(combo);
      setModalMissing(status.missing);
      clearProgress();
      setDialogError(null);
      return;
    }
    void applyWorkers(combo, combo.workers);
  };

  const applyAvailableModels = () => {
    if (!selectedCombo) return;
    const unavailable = new Set(unavailableModels);
    const workers: WorkerAssignment = { ...selectedCombo.workers };
    for (const role of Object.keys(workers) as (keyof WorkerAssignment)[]) {
      const unavailableModel = workers[role];
      if (unavailableModel && unavailable.has(unavailableModel)) {
        const current = currentWorkers[role];
        workers[role] =
          current && modelIsInstalled(current, installedModels) ? current : null;
      }
    }
    const effectiveCombo = { ...selectedCombo, workers };
    const missing = getInstalledStatus(effectiveCombo, installedModels).missing;
    setModalMissing(missing);
    setSelectedCombo(effectiveCombo);
    setUnavailableModels([]);
    if (missing.length) {
      setDialogError(t("settings.combos.unavailableSkipped"));
      return;
    }
    void applyWorkers(
      effectiveCombo,
      workers,
      t("settings.combos.applySuccessWithSkipped", { name: selectedCombo.name }),
    );
  };

  return {
    combos,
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
    closeDialog: () => setSelectedCombo(null),
    continueAnyway: () => {
      if (selectedCombo) void applyWorkers(selectedCombo, selectedCombo.workers);
    },
  };
}
