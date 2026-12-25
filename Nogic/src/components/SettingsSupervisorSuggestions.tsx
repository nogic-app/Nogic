import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useTranslation } from "react-i18next";
import { SettingsSupervisorSuggestionCard } from "@/components/SettingsSupervisorSuggestionCard.tsx";
import { MODEL_CATALOG } from "@/modelCatalog.ts";
import { isModelLoaded } from "@/hooks/useLoadedModels.ts";
import {
  SUGGESTIONS,
  type SuggestedModel,
} from "@/data/modelSuggestions.ts";

interface SettingsSupervisorSuggestionsProps {
  activeModel: string | null;
  activeModelCapabilities: string[];
  activeModelSize: string;
  loadedModels: string[] | null;
  installedModels: string[];
  isRefreshing: boolean;
  status: "checking" | "running" | "offline";
  vramGb: number | null;
  pullingModel: string | null;
  pullStatus: string;
  isCancelling: boolean;
  onUseSuggestion: (model: string) => void;
  onUnloadModel: (model: string) => void;
  onCancelPull: () => void;
  onOpenSupervisorModal: () => void;
}

const SUGGESTED_MODELS = SUGGESTIONS.supervisor;

export function calculateFit(
  sizeStr: string,
  totalVram: number,
): number | null {
  const match = /(\d+(?:\.\d+)?)\s*(GB|GiB|MB|MiB)\b/i.exec(sizeStr);
  if (!match) return null;
  const value = Number(match[1]);
  if (!Number.isFinite(value) || !Number.isFinite(totalVram) || totalVram <= 0) {
    return null;
  }
  const unit = match[2].toUpperCase();
  const modelSizeGb =
    unit === "MB" ? value / 1000 : unit === "MIB" ? value / 1024 : value;
  return Math.max(
    0,
    Math.round(((totalVram - (modelSizeGb + 1.5)) / totalVram) * 100),
  );
}

function getVramFitBadge(
  sizeStr: string,
  totalVram: number,
  vramStr?: string,
): "fitPerfect" | "fitTight" | "fitWont" | null {
  if (vramStr) {
    const rangeMatch =
      /(\d+(?:\.\d+)?)\s*(?:-|–|—)\s*(\d+(?:\.\d+)?)\s*(?:GB|GiB)\b/i.exec(
        vramStr,
      );
    const singleMatch = /(\d+(?:\.\d+)?)\s*(?:GB|GiB)\b/i.exec(vramStr);
    const minVram = Number(rangeMatch?.[1] ?? singleMatch?.[1]);
    const maxVram = Number(rangeMatch?.[2] ?? singleMatch?.[1]);

    if (Number.isFinite(minVram) && Number.isFinite(maxVram)) {
      if (maxVram <= totalVram) return "fitPerfect";
      if (minVram <= totalVram) return "fitTight";
      return "fitWont";
    }
  }

  const fit = calculateFit(sizeStr, totalVram);
  if (fit === null) return null;

  const match = /(\d+(?:\.\d+)?)\s*(GB|GiB|MB|MiB)\b/i.exec(sizeStr);
  if (!match) return null;
  const value = Number(match[1]);
  const unit = match[2].toUpperCase();
  const modelSizeGb =
    unit === "MB" ? value / 1000 : unit === "MIB" ? value / 1024 : value;
  const requiredVram = modelSizeGb + 1.5;

  if (requiredVram < totalVram * 0.8) return "fitPerfect";
  if (requiredVram <= totalVram) return "fitTight";
  return "fitWont";
}

function findBestFitIndex(
  models: SuggestedModel[],
  totalVram: number | null,
): number {
  if (totalVram === null) return 0;
  let bestIndex = 0;
  let bestFit = -1;
  models.forEach((model, index) => {
    const fit = calculateFit(model.size, totalVram);
    if (fit !== null && fit > bestFit) {
      bestIndex = index;
      bestFit = fit;
    }
  });
  return bestIndex;
}

export function SettingsSupervisorSuggestions({
  activeModel,
  activeModelCapabilities,
  activeModelSize,
  loadedModels,
  installedModels,
  isRefreshing,
  status,
  vramGb,
  pullingModel,
  pullStatus,
  isCancelling,
  onUseSuggestion,
  onUnloadModel,
  onCancelPull,
  onOpenSupervisorModal,
}: SettingsSupervisorSuggestionsProps) {
  const { t } = useTranslation();
  const activeSuggestedModel = SUGGESTED_MODELS.find(
    (model) => model.name === activeModel,
  );
  const activeCatalogModel = MODEL_CATALOG.find(
    (model) => model.name === activeModel,
  );
  const activeSuggestion: SuggestedModel | null = activeModel
    ? {
        name: activeModel,
        size:
          activeSuggestedModel?.size ??
          (activeModelSize !== "—"
            ? activeModelSize
            : activeCatalogModel?.sizeLabel.replace(/^~/, "") ?? "—"),
        capabilities:
          activeSuggestedModel?.capabilities ??
          activeModelCapabilities.map((capability) => capability.toUpperCase()),
        vram: activeSuggestedModel?.vram,
      }
    : null;
  const models: SuggestedModel[] = activeSuggestion
    ? [
        activeSuggestion,
        ...SUGGESTED_MODELS.filter((model) => model.name !== activeModel),
      ]
    : SUGGESTED_MODELS;
  const bestFitIndex = findBestFitIndex(models, vramGb);
  const [suggestionIndex, setSuggestionIndex] = useState(() =>
    activeModel ? 0 : bestFitIndex,
  );
  const safeSuggestionIndex = Math.min(suggestionIndex, models.length - 1);
  const suggestion = models[safeSuggestionIndex];
  const suggestionInstalled = installedModels.includes(suggestion.name);
  const suggestionLoaded = isModelLoaded(loadedModels, suggestion.name);
  const isActiveSuggestion = activeModel === suggestion.name;
  const isPullingSuggestion = pullingModel === suggestion.name;
  const fit = vramGb === null ? null : calculateFit(suggestion.size, vramGb);
  const fitBadge =
    vramGb === null
      ? null
      : getVramFitBadge(suggestion.size, vramGb, suggestion.vram);

  useEffect(() => {
    setSuggestionIndex(activeModel ? 0 : bestFitIndex);
  }, [activeModel, bestFitIndex]);

  const moveSuggestion = (direction: -1 | 1) => {
    setSuggestionIndex(
      (current) =>
        (current + direction + models.length) % models.length,
    );
  };

  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-sm font-semibold text-[var(--text-primary)]">
          {t("settings.suggestedForHardware")}
        </h3>
        <div className="flex items-center gap-2">
          <button
            type="button"
            aria-label={t("settings.previousSuggestion")}
            onClick={() => moveSuggestion(-1)}
            className="rounded-md p-1.5 text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-muted)] hover:text-[var(--accent)]"
          >
            <ChevronLeft size={16} aria-hidden="true" />
          </button>
          <span
            aria-live="polite"
            className="min-w-10 text-center text-meta text-[var(--text-secondary)]"
          >
            {safeSuggestionIndex + 1} / {models.length}
          </span>
          <button
            type="button"
            aria-label={t("settings.nextSuggestion")}
            onClick={() => moveSuggestion(1)}
            className="rounded-md p-1.5 text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-muted)] hover:text-[var(--accent)]"
          >
            <ChevronRight size={16} aria-hidden="true" />
          </button>
        </div>
      </div>
      <div className="mb-2 flex justify-center gap-1.5" aria-hidden="true">
        {models.map((item, index) => (
          <span
            key={item.name}
            className={`h-1.5 rounded-full transition-all ${
              index === safeSuggestionIndex
                ? "w-4 bg-[var(--accent)]"
                : "w-1.5 bg-[var(--border-strong)]"
            }`}
          />
        ))}
      </div>
      <div className="flex gap-3 overflow-x-auto pb-1">
        <SettingsSupervisorSuggestionCard
          suggestion={suggestion}
          fitBadge={fitBadge}
          isBestMatch={fit !== null && safeSuggestionIndex === bestFitIndex}
          isActive={isActiveSuggestion}
          isInstalled={suggestionInstalled}
          isLoaded={suggestionLoaded}
          isPulling={isPullingSuggestion}
          isCancelling={isCancelling}
          isRefreshing={isRefreshing}
          pullingModel={pullingModel}
          pullStatus={pullStatus}
          status={status}
          onUseSuggestion={onUseSuggestion}
          onUnloadModel={onUnloadModel}
          onCancelPull={onCancelPull}
          onOpenSupervisorModal={onOpenSupervisorModal}
        />
      </div>
    </div>
  );
}
