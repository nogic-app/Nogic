import { SettingsModelCatalog } from "@/components/SettingsModelCatalog.tsx";
import type { ModelCatalogDefaultFilter } from "@/components/ModelSelectionModal.tsx";
import type {
  CatalogModel,
  WorkerType,
} from "@/data/modelSuggestions.ts";

interface SettingsModelsCatalogsProps {
  isWorkerOpen: boolean;
  workerType: WorkerType | null;
  isSupervisorOpen: boolean;
  supervisorDefaultFilter: ModelCatalogDefaultFilter;
  installedModels: string[];
  isCancelling: boolean;
  onCloseWorker: () => void;
  onCloseSupervisor: () => void;
  onDownload: (
    model: CatalogModel,
    onProgress: (status: string) => void,
  ) => Promise<{ success: boolean; cancelled?: boolean; error?: string }>;
  onCancel: () => void;
  onSelectWorker: (model: string) => void;
  onSelectSupervisor: (model: string) => void;
}

export function SettingsModelsCatalogs({
  isWorkerOpen,
  workerType,
  isSupervisorOpen,
  supervisorDefaultFilter,
  installedModels,
  isCancelling,
  onCloseWorker,
  onCloseSupervisor,
  onDownload,
  onCancel,
  onSelectWorker,
  onSelectSupervisor,
}: SettingsModelsCatalogsProps) {
  return (
    <>
      <SettingsModelCatalog
        isOpen={isWorkerOpen}
        onClose={onCloseWorker}
        workerType={workerType}
        installedModels={installedModels}
        isCancelling={isCancelling}
        onDownload={onDownload}
        onCancel={onCancel}
        onSelectModel={onSelectWorker}
      />
      <SettingsModelCatalog
        isOpen={isSupervisorOpen}
        onClose={onCloseSupervisor}
        workerType="supervisor"
        defaultFilter={supervisorDefaultFilter}
        installedModels={installedModels}
        isCancelling={isCancelling}
        onDownload={onDownload}
        onCancel={onCancel}
        onSelectModel={onSelectSupervisor}
      />
    </>
  );
}
