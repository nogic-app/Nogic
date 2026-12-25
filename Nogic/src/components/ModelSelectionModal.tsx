import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { ModelCard } from "@/components/ModelCard.tsx";
import {
  MODEL_CATALOG,
  SUGGESTIONS,
  type CatalogModel,
  type CatalogType,
  type ModelSelectionType,
} from "@/data/modelSuggestions.ts";
import { modelPullProgress } from "@/modelPullProgress.ts";
import { isModelInstalled } from "@/modelSettingsUtils.ts";

type CatalogFilter =
  | "all"
  | "vision"
  | "tools"
  | "thinking"
  | "embedding"
  | "whisper";

export type ModelCatalogDefaultFilter = "all" | "supervisor";

interface ModelSelectionModalProps {
  isOpen: boolean;
  onClose: () => void;
  workerType: ModelSelectionType;
  defaultFilter?: ModelCatalogDefaultFilter;
  installedModels: Array<string | { name?: string | null }>;
  onSelectModel: (model: string) => void;
  onDownload: (
    model: CatalogModel,
    onProgress: (status: string) => void,
  ) => Promise<{ success: boolean; cancelled?: boolean; error?: string }>;
  onCancel: (modelName: string) => void;
  isCancelling: boolean;
}

const FILTERS: ReadonlyArray<CatalogFilter> = [
  "all",
  "vision",
  "tools",
  "thinking",
  "embedding",
  "whisper",
];

const DEFAULT_FILTER: Record<ModelSelectionType, CatalogFilter> = {
  router: "all",
  librarian: "embedding",
  architect: "tools",
  judge: "all",
  scout: "vision",
  scribe: "whisper",
  supervisor: "all",
};

const SUPERVISOR_CAPABILITIES = new Set<string>(["tools", "thinking", "vision"]);

function getModelSizeGb(size: string): number | null {
  const match = /(\d+(?:\.\d+)?)\s*(GB|GiB|MB|MiB)\b/i.exec(size);
  if (!match) return null;
  const value = Number(match[1]);
  if (!Number.isFinite(value)) return null;
  const unit = match[2].toUpperCase();
  return unit === "GB"
    ? value
    : unit === "GIB"
      ? (value * 1024) / 1000
      : unit === "MB"
        ? value / 1000
        : (value * 1.024) / 1000;
}

function isSupervisorCapable(model: CatalogModel): boolean {
  const sizeGb = getModelSizeGb(model.size);
  return (
    sizeGb !== null &&
    sizeGb > 1.5 &&
    model.types.some((type) => SUPERVISOR_CAPABILITIES.has(type))
  );
}

const SUPERVISOR_MODELS: CatalogModel[] = (() => {
  const models = new Map(
    MODEL_CATALOG.filter(isSupervisorCapable).map((model) => [
      model.name,
      { ...model, types: [...model.types] },
    ]),
  );
  for (const suggestion of SUGGESTIONS.supervisor) {
    const sizeGb = getModelSizeGb(suggestion.size);
    if (sizeGb === null || sizeGb <= 1.5) continue;
    const capabilities = suggestion.capabilities
      .map((capability) => capability.toLowerCase())
      .filter(
        (capability): capability is CatalogType =>
          SUPERVISOR_CAPABILITIES.has(capability),
      );
    if (!capabilities.length) continue;

    const existing = models.get(suggestion.name);
    if (existing) {
      existing.types = [...new Set([...existing.types, ...capabilities])];
    } else {
      models.set(suggestion.name, {
        name: suggestion.name,
        size: suggestion.size,
        vram: "—",
        types: ["general", ...capabilities],
      });
    }
  }
  return [...models.values()];
})();

export function ModelSelectionModal({
  isOpen,
  onClose,
  workerType,
  defaultFilter,
  installedModels,
  onSelectModel,
  onDownload,
  onCancel,
  isCancelling,
}: ModelSelectionModalProps) {
  const { t } = useTranslation();
  const [search, setSearch] = useState("");
  const [activeFilter, setActiveFilter] = useState<CatalogFilter>("all");
  const [installedOnly, setInstalledOnly] = useState(false);
  const [pullState, setPullState] = useState<
    Record<string, { progress: number; status: string }>
  >({});

  useEffect(() => {
    if (isOpen) {
      setSearch("");
      setActiveFilter(DEFAULT_FILTER[workerType]);
    }
  }, [defaultFilter, isOpen, workerType]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const query = search.trim().toLocaleLowerCase();
  const catalog =
    workerType === "supervisor" && defaultFilter !== "all"
      ? SUPERVISOR_MODELS
      : MODEL_CATALOG;
  const displayModels = installedOnly
    ? (installedModels || []).map((inst) => {
        const instName = typeof inst === "string" ? inst : (inst.name || "");
        const instClean = instName.toLowerCase().trim();

        const catalogMatch = catalog.find((model) => {
          const catName = (model.name || "").toLowerCase().trim();
          return (
            catName === instClean ||
            catName === `${instClean}:latest` ||
            `${catName}:latest` === instClean
          );
        });

        if (catalogMatch) return catalogMatch;

        return {
          name: instName,
          size: "Custom Model",
          vram: "—",
          types: ["tools"] as CatalogType[],
        };
      })
    : catalog;
  const models = displayModels.filter((model) => {
    const matchesSearch =
      !query ||
      model.name.toLocaleLowerCase().includes(query) ||
      model.types.some((type) => type.includes(query));
    const matchesFilter =
      activeFilter === "all" || model.types.includes(activeFilter);
    return model.name.trim().length > 0 && matchesSearch && matchesFilter;
  });

  const useModel = (model: CatalogModel) => {
    onSelectModel(model.name);
    onClose();
  };

  const downloadModel = async (model: CatalogModel) => {
    setPullState((current) => ({
      ...current,
      [model.name]: { progress: 0, status: "pulling" },
    }));
    try {
      const result = await onDownload(model, (status) => {
        const progress = modelPullProgress(status);
        setPullState((current) => ({
          ...current,
          [model.name]: {
            progress,
            status: progress === 100 ? "installed" : "pulling",
          },
        }));
      });
      setPullState((current) => ({
        ...current,
        [model.name]: result.success
          ? { progress: 100, status: "installed" }
          : { progress: 0, status: "failed" },
      }));
      return result;
    } catch (error) {
      setPullState((current) => ({
        ...current,
        [model.name]: { progress: 0, status: "failed" },
      }));
      throw error;
    }
  };

  return (
    <div
      className="fixed inset-0 z-[110] flex items-center justify-center bg-[var(--overlay)] p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="model-selection-title"
        className="flex max-h-[85vh] w-full max-w-3xl flex-col overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg)]"
      >
        <header className="border-b border-[var(--border)] p-5">
          <div className="flex items-center justify-between gap-4">
            <h2
              id="model-selection-title"
              className="text-lg font-semibold text-[var(--text-primary)]"
            >
              {t("settings.selectModel")}
            </h2>
            <button
              type="button"
              aria-label={t("settings.close")}
              onClick={onClose}
              className="sidebar-icon-button rounded-md p-1"
            >
              <X size={18} aria-hidden="true" />
            </button>
          </div>
          <input
            type="search"
            autoFocus
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t("settings.searchModels")}
            aria-label={t("settings.searchModels")}
            className="mt-4 w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:border-[var(--accent)] focus:outline-none"
          />
          <div
            className="mt-3 flex flex-wrap gap-2"
            role="group"
            aria-label={t("settings.modelFilter.allModels")}
          >
            {(["allModels", "installedOnly"] as const).map((filter) => {
              const isActive =
                installedOnly === (filter === "installedOnly");
              return (
                <button
                  type="button"
                  key={filter}
                  aria-pressed={isActive}
                  onClick={() => setInstalledOnly(filter === "installedOnly")}
                  className={`rounded-full border px-3 py-1 text-meta transition-colors ${
                    isActive
                      ? "border-[var(--accent)] bg-[var(--accent-subtle)] text-[var(--accent)]"
                      : "border-[var(--border)] bg-[var(--bg-muted)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {t(`settings.modelFilter.${filter}`)}
                </button>
              );
            })}
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {FILTERS.map((filter) => (
              <button
                type="button"
                key={filter}
                aria-pressed={activeFilter === filter}
                onClick={() => setActiveFilter(filter)}
                className={`rounded-full border px-3 py-1 text-meta transition-colors ${
                  activeFilter === filter
                    ? "border-[var(--accent)] bg-[var(--accent-subtle)] text-[var(--accent)]"
                    : "border-[var(--border)] bg-[var(--bg-muted)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {t(`settings.modelFilter.${filter}`)}
              </button>
            ))}
          </div>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto p-4">
          {models.length ? (
            models.map((model) => (
              <ModelCard
                key={model.name}
                model={model}
                isInstalled={
                  isModelInstalled(model, installedModels) ||
                  pullState[model.name]?.status === "installed"
                }
                isPulling={pullState[model.name]?.status === "pulling"}
                progress={pullState[model.name]?.progress || 0}
                isCancelling={isCancelling}
                onDownload={downloadModel}
                onCancel={onCancel}
                onUse={useModel}
              />
            ))
          ) : (
            <p className="py-8 text-center text-sm text-[var(--text-secondary)]">
              {t("settings.noModelsFound")}
            </p>
          )}
        </div>
      </section>
    </div>
  );
}
