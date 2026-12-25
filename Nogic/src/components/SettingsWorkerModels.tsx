import { useTranslation } from "react-i18next";
import { SettingsToggle } from "@/components/SettingsToggle.tsx";
import { SettingsWorkerRow } from "@/components/SettingsWorkerRow.tsx";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import type { WorkerModelSettingKey } from "@/contexts/settingsSchema.ts";
import type { WorkerType } from "@/data/modelSuggestions.ts";

interface SettingsWorkerModelsProps {
  installedModels: string[];
  isRefreshing: boolean;
  status: "checking" | "running" | "offline";
  pullingModel: string | null;
  pullStatus: string;
  isCancelling: boolean;
  removingModel: string | null;
  onOpenModal: (workerType: WorkerType) => void;
  onPull: (model: string) => void;
  onCancel: () => void;
  onRemove: (model: string) => void;
}

const WORKERS: ReadonlyArray<{
  key: WorkerModelSettingKey;
  workerType: WorkerType;
  name: string;
  description: string;
  required?: boolean;
}> = [
  {
    key: "worker_router_model",
    workerType: "router",
    name: "workerRouter",
    description: "workerRouterDescription",
  },
  {
    key: "worker_librarian_model",
    workerType: "librarian",
    name: "workerLibrarian",
    description: "workerLibrarianDescription",
    required: true,
  },
  {
    key: "worker_architect_model",
    workerType: "architect",
    name: "workerArchitect",
    description: "workerArchitectDescription",
  },
  {
    key: "worker_judge_model",
    workerType: "judge",
    name: "workerJudge",
    description: "workerJudgeDescription",
  },
  {
    key: "worker_scout_model",
    workerType: "scout",
    name: "workerScout",
    description: "workerScoutDescription",
  },
  {
    key: "worker_scribe_model",
    workerType: "scribe",
    name: "workerScribe",
    description: "workerScribeDescription",
  },
];

export function SettingsWorkerModels({
  installedModels,
  isRefreshing,
  status,
  pullingModel,
  pullStatus,
  isCancelling,
  removingModel,
  onOpenModal,
  onPull,
  onCancel,
  onRemove,
}: SettingsWorkerModelsProps) {
  const { t } = useTranslation();
  const {
    enable_worker_routing,
    worker_router_model,
    worker_librarian_model,
    worker_architect_model,
    worker_judge_model,
    worker_scout_model,
    worker_scribe_model,
    setEnableWorkerRouting,
    setWorkerModel,
  } = useSettings();
  const models: Record<WorkerModelSettingKey, string> = {
    worker_router_model,
    worker_librarian_model,
    worker_architect_model,
    worker_judge_model,
    worker_scout_model,
    worker_scribe_model,
  };

  return (
    <section className="rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] px-4">
      <h3 className="pt-4 text-sm font-semibold text-[var(--text-primary)]">
        {t("settings.workerModels")}
      </h3>
      <div className="border-b border-[var(--border)]">
        <SettingsToggle
          label={t("settings.enableWorkerRouting")}
          checked={enable_worker_routing}
          onChange={setEnableWorkerRouting}
        />
      </div>
      {WORKERS.map(({ key, workerType, name, description, required }) => (
        <SettingsWorkerRow
          key={key}
          modelKey={key}
          workerType={workerType}
          name={name}
          description={description}
          required={required}
          model={models[key]}
          installedModels={installedModels}
          isRefreshing={isRefreshing}
          status={status}
          pullingModel={pullingModel}
          pullStatus={pullStatus}
          isCancelling={isCancelling}
          removingModel={removingModel}
          onModelChange={setWorkerModel}
          onOpenModal={onOpenModal}
          onPull={onPull}
          onCancel={onCancel}
          onRemove={onRemove}
        />
      ))}
    </section>
  );
}
