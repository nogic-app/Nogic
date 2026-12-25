import { useTranslation } from "react-i18next";
import { MODEL_CATALOG, SUGGESTIONS } from "@/data/modelSuggestions.ts";
import type {
  ComboPreset,
  HardwareTier,
  WorkerAssignment,
} from "@/data/combos.ts";
import { getInstalledStatus, matchesCurrentConfig } from "@/utils/combos.ts";

interface ComboCardProps {
  combo: ComboPreset;
  installedModels: string[];
  currentWorkers: WorkerAssignment;
  unavailableModels: string[];
  isApplying: boolean;
  onApply: (combo: ComboPreset) => void;
}

const WORKERS = [
  "supervisor",
  "router",
  "architect",
  "judge",
  "scout",
  "librarian",
  "scribe",
] as const satisfies readonly (keyof WorkerAssignment)[];

const QUALITY_LABEL: Record<HardwareTier, "qualityBasic" | "qualityStandard" | "qualityEnhanced"> = {
  cpu: "qualityBasic",
  "4gb": "qualityBasic",
  "6gb": "qualityStandard",
  "8gb": "qualityStandard",
  "12gb": "qualityEnhanced",
  "16gb": "qualityEnhanced",
};

type QualityLabel = (typeof QUALITY_LABEL)[HardwareTier];

const QUALITY_STYLES: Record<QualityLabel, string> = {
  qualityBasic: "bg-[var(--bg-muted)] text-[var(--text-tertiary)]",
  qualityStandard: "bg-[var(--warning-bg)] text-[var(--warning)]",
  qualityEnhanced: "bg-[var(--accent-subtle)] text-[var(--accent)]",
};

const SIZE_ESTIMATES: Record<string, number> = {
  "phi3:latest": 3.8,
};

function sizeInGb(label: string): number | null {
  const match = /([\d.]+)\s*(GB|GiB|MB|MiB)\b/i.exec(label);
  if (!match) return null;
  const value = Number(match[1]);
  const unit = match[2].toLowerCase();
  return unit === "gb" ? value : unit === "gib" ? value * 1.024 : value / 1000;
}

export function estimateModelSizeGb(model: string): number {
  const catalogSize =
    MODEL_CATALOG.find((entry) => entry.name === model)?.size ??
    Object.values(SUGGESTIONS)
      .flat()
      .find((entry) => entry.name === model)?.size;
  if (catalogSize) {
    const parsed = sizeInGb(catalogSize);
    if (parsed !== null) return parsed;
  }
  if (SIZE_ESTIMATES[model] !== undefined) return SIZE_ESTIMATES[model];
  const parameterSize = /:(\d+(?:\.\d+)?)b$/i.exec(model);
  return parameterSize ? Number(parameterSize[1]) * 0.65 : 1;
}

export function formatModelSizeGb(size: number): string {
  return size > 0 && size < 0.05 ? "<0.1" : size.toFixed(1);
}

function isInstalled(model: string, installedModels: string[]): boolean {
  const normalized = model.trim().toLocaleLowerCase().replace(/:latest$/, "");
  return installedModels.some(
    (installed) =>
      installed.trim().toLocaleLowerCase().replace(/:latest$/, "") === normalized,
  );
}

export function ComboCard({
  combo,
  installedModels,
  currentWorkers,
  unavailableModels,
  isApplying,
  onApply,
}: ComboCardProps) {
  const { t } = useTranslation();
  const status = getInstalledStatus(combo, installedModels);
  const active = matchesCurrentConfig(combo, currentWorkers);
  const unavailable = WORKERS.some((worker) => {
    const model = combo.workers[worker];
    return (
      (!model && worker !== "scribe") ||
      (model !== null && unavailableModels.includes(model))
    );
  });
  const missingSizeGb = [...new Set(status.missing)].reduce(
    (total, model) => total + estimateModelSizeGb(model),
    0,
  );
  const allInstalled = status.missing.length === 0;
  const qualityLabel = QUALITY_LABEL[combo.tier];
  const buttonLabel = unavailable
    ? t("settings.combos.unavailable")
    : allInstalled
      ? t("settings.combos.readyToUse")
      : t("settings.combos.downloadAndUse");
  const buttonTitle = unavailable
    ? t("settings.combos.unavailableModel")
    : allInstalled
      ? undefined
      : t("settings.combos.downloadTooltip", {
          count: status.missing.length,
          size: formatModelSizeGb(missingSizeGb),
        });

  return (
    <article
      className={`flex w-full flex-col space-y-3 rounded-xl border bg-[var(--bg-elevated)] p-5 transition-colors ${
        active
          ? "border-[var(--accent)] ring-1 ring-[var(--focus)]"
          : "border-[var(--border)] hover:border-[var(--focus)]"
      }`}
    >
      <header className="flex items-start justify-between gap-2">
        <h3 className="text-base font-semibold text-[var(--text-primary)]">
          {combo.name}
        </h3>
        <div className="flex shrink-0 items-center gap-1.5">
          <span
            className={`rounded px-2 py-1 text-meta font-medium ${QUALITY_STYLES[qualityLabel]}`}
          >
            {t(`settings.${qualityLabel}`)}
          </span>
          {active ? (
            <span className="rounded bg-[var(--accent)] px-2 py-0.5 text-[10px] font-semibold uppercase text-[var(--on-accent)]">
              {t("settings.combos.active")}
            </span>
          ) : null}
        </div>
      </header>

      <div>
        <p className="line-clamp-2 text-sec text-[var(--text-secondary)]">
          {combo.philosophy}
        </p>
        <p className="mt-1 text-meta italic text-[var(--text-tertiary)]">
          {combo.bestFor}
        </p>
      </div>

      <table className="w-full border-collapse text-left">
        <tbody>
          {WORKERS.map((worker) => {
            const model = combo.workers[worker];
            const modelUnavailable =
              (worker !== "scribe" && !model) ||
              (model !== null && unavailableModels.includes(model));
            const installed = model ? isInstalled(model, installedModels) : false;
            const showAuto = worker === "scribe" && !installed && !modelUnavailable;

            return (
              <tr
                key={worker}
                className="border-b border-[var(--border)]/50 last:border-0"
              >
                <th
                  scope="row"
                  className="py-1 pr-3 text-left text-meta font-medium text-[var(--text-secondary)]"
                >
                  {worker[0].toUpperCase() + worker.slice(1)}
                </th>
                <td className="py-1 text-xs text-[var(--text-primary)]">
                  {model ? (
                    <span className="font-mono">
                      {model}{" "}
                      <span className="text-[var(--text-secondary)]">
                        {formatModelSizeGb(estimateModelSizeGb(model))}GB
                      </span>
                    </span>
                  ) : (
                    <span className="font-mono text-[var(--text-tertiary)]">—</span>
                  )}
                </td>
                <td className="w-10 py-1 pl-2 text-right text-xs">
                  {modelUnavailable ? (
                    <span
                      className="text-[var(--danger)]"
                      title={t("settings.combos.unavailableModel")}
                      aria-label={t("settings.combos.unavailableModel")}
                    >
                      —
                    </span>
                  ) : installed ? (
                    <span className="text-green-600" aria-label="Installed">
                      ✓
                    </span>
                  ) : showAuto ? (
                    <span
                      className="text-[var(--text-tertiary)]"
                      title={t("settings.combos.autoDownload")}
                    >
                      {t("settings.combos.autoDownload")}
                    </span>
                  ) : (
                    <span
                      className="text-[var(--warning)]"
                      aria-label="Will download"
                    >
                      ↓
                    </span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <p className="text-meta text-[var(--text-secondary)]">
        {t("settings.combos.metrics", {
          sequential: combo.estimatedVramGb.toFixed(1),
          peak: combo.maxParallelVramGb.toFixed(1),
          min: combo.estimatedGenerationSec[0],
          max: combo.estimatedGenerationSec[1],
        })}
      </p>

      <footer className="flex min-w-0 items-center justify-between gap-3 border-t border-[var(--border)] pt-3">
        <span className="min-w-0 text-xs text-[var(--text-tertiary)]">
          {t("settings.combos.installedStatus", {
            installed: status.installed,
            total: status.total,
          })}
        </span>
        <button
          type="button"
          disabled={isApplying || unavailable}
          title={buttonTitle}
          onClick={() => onApply(combo)}
          className={`shrink-0 whitespace-nowrap rounded-lg bg-[var(--fill)] px-4 py-2 text-sm font-medium text-[var(--on-accent)] transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50 ${
            allInstalled ? "" : "ring-1 ring-[var(--warning)]"
          }`}
        >
          {buttonLabel}
        </button>
      </footer>
    </article>
  );
}
