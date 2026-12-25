import {
  ModelSelectionModal,
  type ModelCatalogDefaultFilter,
} from "@/components/ModelSelectionModal.tsx";
import type {
  CatalogModel,
  ModelSelectionType,
} from "@/data/modelSuggestions.ts";

interface SettingsModelCatalogProps {
  isOpen: boolean;
  workerType: ModelSelectionType | null;
  defaultFilter?: ModelCatalogDefaultFilter;
  installedModels: string[];
  isCancelling: boolean;
  onClose: () => void;
  onDownload: (
    model: CatalogModel,
    onProgress: (status: string) => void,
  ) => Promise<{ success: boolean; cancelled?: boolean; error?: string }>;
  onCancel: (modelName: string) => void;
  onSelectModel: (model: string) => void;
}

export function SettingsModelCatalog({
  isOpen,
  workerType,
  defaultFilter,
  installedModels,
  isCancelling,
  onClose,
  onDownload,
  onCancel,
  onSelectModel,
}: SettingsModelCatalogProps) {
  if (!workerType) return null;
  return (
    <ModelSelectionModal
      isOpen={isOpen}
      onClose={onClose}
      workerType={workerType}
      defaultFilter={defaultFilter}
      installedModels={installedModels}
      onDownload={onDownload}
      onCancel={onCancel}
      isCancelling={isCancelling}
      onSelectModel={onSelectModel}
    />
  );
}
