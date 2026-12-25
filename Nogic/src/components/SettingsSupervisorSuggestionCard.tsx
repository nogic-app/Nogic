import { Grid } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button.tsx";
import type { SuggestedModel } from "@/data/modelSuggestions.ts";

type FitBadge = "fitPerfect" | "fitTight" | "fitWont";

interface SettingsSupervisorSuggestionCardProps {
  suggestion: SuggestedModel;
  fitBadge: FitBadge | null;
  isBestMatch: boolean;
  isActive: boolean;
  isInstalled: boolean;
  isLoaded: boolean;
  isPulling: boolean;
  isCancelling: boolean;
  isRefreshing: boolean;
  pullingModel: string | null;
  pullStatus: string;
  status: "checking" | "running" | "offline";
  onUseSuggestion: (model: string) => void;
  onUnloadModel: (model: string) => void;
  onCancelPull: () => void;
  onOpenSupervisorModal: () => void;
}

export function SettingsSupervisorSuggestionCard({
  suggestion,
  fitBadge,
  isBestMatch,
  isActive,
  isInstalled,
  isLoaded,
  isPulling,
  isCancelling,
  isRefreshing,
  pullingModel,
  pullStatus,
  status,
  onUseSuggestion,
  onUnloadModel,
  onCancelPull,
  onOpenSupervisorModal,
}: SettingsSupervisorSuggestionCardProps) {
  const { t } = useTranslation();

  return (
    <article className="min-w-[300px] flex-1 rounded-xl border border-[var(--border)] bg-[var(--bg)] p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-sm font-medium text-[var(--text-primary)]">
              {suggestion.name}
            </span>
            {isBestMatch ? (
              <span className="rounded-full bg-[var(--accent-subtle)] px-2 py-0.5 text-[10px] uppercase tracking-wide text-[var(--accent)]">
                {t("settings.bestMatch")}
              </span>
            ) : null}
          </div>
          <p className="mt-1 text-meta text-[var(--text-secondary)]">
            {suggestion.size}
          </p>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-1.5">
        {suggestion.capabilities.map((capability) => (
          <span
            key={capability}
            className="rounded-full bg-[var(--accent-subtle)] px-2 py-0.5 text-[10px] uppercase tracking-wide text-[var(--accent)]"
          >
            {capability}
          </span>
        ))}
      </div>
      {fitBadge ? (
        <div className="mt-4">
          <span
            className={`inline-flex rounded-full px-2.5 py-1 text-xs font-medium ${
              fitBadge === "fitPerfect"
                ? "bg-green-500/15 text-green-600 dark:text-green-400"
                : fitBadge === "fitTight"
                  ? "bg-yellow-500/15 text-yellow-600 dark:text-yellow-400"
                  : "bg-red-500/15 text-red-600 dark:text-red-400"
            }`}
          >
            {t(`settings.${fitBadge}`)}
          </span>
        </div>
      ) : null}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          onClick={onOpenSupervisorModal}
          className="flex items-center gap-1 text-xs text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
        >
          <Grid className="h-3.5 w-3.5" aria-hidden="true" />
          {t("settings.seeAllSupervisors")}
        </button>
        <div className="flex flex-wrap justify-end gap-2">
          {isPulling ? (
            <Button
              variant="outline"
              disabled={isCancelling}
              onClick={onCancelPull}
            >
              {isCancelling ? t("settings.cancelling") : t("settings.cancel")}
            </Button>
          ) : (
            <>
              <Button
                variant={isActive ? "outline" : "accent"}
                disabled={
                  isActive ||
                  isRefreshing ||
                  pullingModel !== null ||
                  (status !== "running" && !isInstalled)
                }
                onClick={() => onUseSuggestion(suggestion.name)}
              >
                {isActive
                  ? t("settings.active")
                  : t("settings.useAsSupervisor")}
              </Button>
              {isLoaded ? (
                <Button
                  variant="outline"
                  disabled={
                    status !== "running" ||
                    isRefreshing ||
                    pullingModel !== null
                  }
                  onClick={() => onUnloadModel(suggestion.name)}
                >
                  {t("settings.unloadModel")}
                </Button>
              ) : null}
            </>
          )}
        </div>
      </div>
      {isPulling && pullStatus ? (
        <p
          role="status"
          className="mt-2 text-meta text-[var(--text-secondary)]"
        >
          {pullStatus}
        </p>
      ) : null}
    </article>
  );
}
