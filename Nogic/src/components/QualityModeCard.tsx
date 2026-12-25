import { useTranslation } from "react-i18next";
import { Grid } from "lucide-react";

export interface ModelCapabilities {
  tier: 1 | 2 | 3;
  tier_label: "Basic" | "Standard" | "Enhanced";
  workers: Record<
    "supervisor" | "architect" | "judge" | "router" | "scout" | "librarian" | "scribe",
    { model: string | null; size_b: number | null; tier: 1 | 2 | 3; installed: boolean }
  >;
  missing_workers: string[];
  capabilities: {
    scout_image_validation: boolean;
    supervisor_rich_queries: boolean;
    judge_content_review: boolean;
    multi_chart_decks: boolean;
    max_hero_images: 1 | 2 | 3;
  };
}

interface Props {
  capabilities: ModelCapabilities | null;
  hardwareLabel: string;
  onOpenCombosModal: () => void;
}

const CORE_WORKERS = ["supervisor", "architect", "judge", "router", "scout"] as const;

export function QualityModeCard({
  capabilities,
  hardwareLabel,
  onOpenCombosModal,
}: Props) {
  const { t } = useTranslation();
  const tierLabels = {
    1: t("settings.qualityBasic"),
    2: t("settings.qualityStandard"),
    3: t("settings.qualityEnhanced"),
  } as const;
  const installed = capabilities
    ? CORE_WORKERS.filter((role) => capabilities.workers[role].installed).length
    : 0;

  return (
    <section className="rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-4">
      <div className="mb-4 flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          <h3 className="text-base font-semibold text-[var(--text-primary)]">
            {t("settings.qualityMode")}
            {capabilities ? `: ${tierLabels[capabilities.tier]}` : null}
          </h3>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            {capabilities
              ? `${hardwareLabel} · ${installed} of ${CORE_WORKERS.length} workers installed`
              : hardwareLabel}
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenCombosModal}
          className="flex shrink-0 items-center gap-1.5 text-sm text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
        >
          <Grid className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{t("settings.combos.seeAllTiers")}</span>
        </button>
      </div>
      {capabilities ? (
        <>
          <p className="mt-3 text-sec font-medium">{t("settings.qualityBreakdown")}</p>
          <ul className="mt-2 space-y-1 text-sec">
            {CORE_WORKERS.map((role) => {
              const worker = capabilities.workers[role];
              return (
                <li key={role} className="text-[var(--text-secondary)]">
                  • {role[0].toUpperCase() + role.slice(1)}:{" "}
                  {worker.installed && worker.model
                    ? `${worker.model} (${tierLabels[worker.tier]})`
                    : `${t("settings.qualityNotInstalled")} (${tierLabels[1]})`}
                </li>
              );
            })}
          </ul>
          {capabilities.tier < 3 ? (
            <p className="mt-3 text-sec text-[var(--text-secondary)]">
              ⓘ {t("settings.qualityUpgradeHint")}
            </p>
          ) : null}
        </>
      ) : (
        <p className="text-sec text-[var(--text-secondary)]">{t("settings.loading")}</p>
      )}
    </section>
  );
}
