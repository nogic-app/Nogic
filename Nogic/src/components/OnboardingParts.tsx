import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { Pill } from "./Pill.tsx";
import { modelFit, type ModelRecommendation } from "@/modelRecommendations.ts";
import { MODEL_CATALOG, type ModelOption } from "@/modelCatalog.ts";
import type { HardwareInfo } from "@/types/hardware";

/** Title + one-sentence explanation shared by every onboarding step. */
export function StepHeading({ title, body }: { title: string; body: string }) {
  return (
    <div>
      <h1 className="mt-2 mb-2 text-2xl font-semibold text-[var(--text-primary)]">
        {title}
      </h1>
      <p className="text-sm text-[var(--text-secondary)]">{body}</p>
    </div>
  );
}

export function OnboardingLayout({
  step,
  stepCount,
  title,
  description,
  logo,
  continueLabel,
  continueDisabled,
  onBack,
  onContinue,
  children,
}: {
  step: number;
  stepCount: number;
  title: string;
  description: string;
  logo: string;
  continueLabel: string;
  continueDisabled: boolean;
  onBack: () => void;
  onContinue: () => void;
  children: ReactNode;
}) {
  const { t } = useTranslation();

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={t("onboarding.welcomeTitle")}
      className="fixed inset-x-0 bottom-0 top-8 z-[100] flex overflow-hidden"
    >
      <aside className="flex w-2/5 shrink-0 flex-col justify-between bg-[var(--fill)] p-12 text-white">
        <img src={logo} alt="Nogic" className="h-8 w-auto self-start" />
        <div>
          <h2 className="mb-4 text-4xl font-semibold">
            {t("onboarding.brandHeadline")}
          </h2>
          <p className="text-sm text-white/80">
            {t("onboarding.brandDescription")}
          </p>
        </div>
        <p className="text-xs text-white/60">
          {t("onboarding.brandFooter")}
        </p>
      </aside>
      <section className="relative flex w-3/5 min-w-0 flex-col bg-[var(--bg)] p-12">
        <header className="shrink-0">
          <p className="text-xs font-semibold tracking-wider text-[var(--text-secondary)] uppercase">
            {t("onboarding.step", { current: step, total: stepCount }).toUpperCase()}
          </p>
          <StepHeading title={title} body={description} />
        </header>
        <div className="mt-8 min-h-0 flex-1 overflow-y-auto">{children}</div>
        <nav className="mt-8 flex shrink-0 items-center justify-between">
          <div
            aria-label={t("onboarding.step", { current: step, total: stepCount })}
            className="flex items-center gap-2"
          >
            {Array.from({ length: stepCount }, (_, index) => (
              <span
                key={index}
                aria-hidden="true"
                className={cn(
                  "rounded-full",
                  index + 1 === step
                    ? "h-1.5 w-6 bg-[var(--accent)]"
                    : "h-1.5 w-1.5 bg-[var(--border-strong)]",
                )}
              />
            ))}
          </div>
          <div className="flex items-center gap-4">
            <button
              type="button"
              onClick={onBack}
              disabled={step === 1}
              className="flex items-center gap-2 text-sm font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)] disabled:cursor-not-allowed disabled:opacity-50"
            >
              <ArrowLeft aria-hidden="true" size={16} />
              {t("onboarding.back")}
            </button>
            <button
              type="button"
              onClick={onContinue}
              disabled={continueDisabled}
              className="flex items-center gap-2 rounded-lg bg-[var(--fill)] px-4 py-2 text-sm font-medium text-white disabled:cursor-not-allowed disabled:opacity-50"
            >
              {continueLabel}
              <ArrowRight aria-hidden="true" size={16} />
            </button>
          </div>
        </nav>
      </section>
    </div>
  );
}

interface ModelRowProps {
  model: ModelOption;
  hardware: HardwareInfo | null;
  /** True for the first model that fits the detected hardware. */
  featured: boolean;
  selected: boolean;
  onSelect: () => void;
}

/** One selectable entry from the Settings model advisor. */
export function OnboardingModelList({
  hardware,
  installedModels,
  onSelect,
  recommendations,
  selectedModel,
}: {
  hardware: HardwareInfo | null;
  installedModels: Array<string | { name?: string | null }>;
  onSelect: (model: ModelOption) => void;
  recommendations: ModelRecommendation[];
  selectedModel: string;
}) {
  const { t } = useTranslation();
  const [showAll, setShowAll] = useState(false);
  const [installedOnly, setInstalledOnly] = useState(true);
  const displayModels: ModelRecommendation[] = installedOnly
    ? (installedModels || []).map((inst) => {
        const instName = typeof inst === "string" ? inst : (inst.name || "");
        const instClean = instName.toLowerCase().trim();

        const catalogMatch = MODEL_CATALOG.find((model) => {
          const catName = (model.name || "").toLowerCase().trim();
          return (
            catName === instClean ||
            catName === `${instClean}:latest` ||
            `${catName}:latest` === instClean
          );
        });

        if (catalogMatch) {
          const recommendation = recommendations.find(
            ({ model }) => model.name === catalogMatch.name,
          );
          return {
            model: catalogMatch,
            fit: recommendation?.fit ?? modelFit(catalogMatch, hardware),
            featured: recommendation?.featured ?? false,
          };
        }

        const model: ModelOption = {
          name: instName,
          sizeLabel: "Custom Model",
          requiredVramGb: 0,
          cpuOnly: true,
          capabilities: ["tools"],
        };
        return { model, fit: "unknown", featured: false };
      })
    : recommendations;
  const visible = showAll
    ? displayModels
    : displayModels.slice(0, 5);

  console.error("DEBUG_INSTALLED_FRONTEND:", installedModels);
  return (
    <>
      <div
        className="mt-5 flex gap-2"
        role="group"
        aria-label={t("settings.modelFilter.allModels")}
      >
        {(["allModels", "installedOnly"] as const).map((filter) => {
          const isActive = installedOnly === (filter === "installedOnly");
          return (
            <button
              type="button"
              key={filter}
              aria-pressed={isActive}
              onClick={() => {
                setInstalledOnly(filter === "installedOnly");
                setShowAll(false);
              }}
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
      <ul className="mt-5 flex w-full max-w-md flex-col gap-3">
        {visible.map(({ model, featured }) => (
          <li key={model.name}>
            <OnboardingModelRow
              model={model}
              hardware={hardware}
              featured={featured}
              selected={selectedModel === model.name}
              onSelect={() => onSelect(model)}
            />
          </li>
        ))}
      </ul>
      {displayModels.length > 5 ? (
        <button
          type="button"
          onClick={() => setShowAll((value) => !value)}
          className="mt-3 text-sec text-[var(--accent)] hover:underline"
        >
          {showAll
            ? t("settings.showLessModels")
            : t("settings.showAllModels", { count: displayModels.length })}
        </button>
      ) : null}
      {displayModels.length === 0 ? (
        <p className="mt-3 text-sec text-[var(--text-secondary)]">
          {t("settings.noModelsFound")}
        </p>
      ) : null}
    </>
  );
}

function OnboardingModelRow({
  model,
  hardware,
  featured,
  selected,
  onSelect,
}: ModelRowProps) {
  const { t } = useTranslation();
  const fit = modelFit(model, hardware);
  const recommended = fit === "recommended" && featured;
  const badge =
    fit === "tight"
      ? { label: t("settings.tightFit"), variant: "warning" as const }
      : fit === "wont-fit"
        ? { label: t("settings.wontFit"), variant: "danger" as const }
        : null;

  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onSelect}
      className={cn(
        "flex w-full items-center justify-between gap-4 rounded-xl border p-4 text-start transition-colors",
        selected
          ? "border-[var(--accent)] bg-[var(--accent-subtle)]"
          : "border-[var(--border)] bg-[var(--bg-muted)] hover:border-[var(--accent)]",
      )}
    >
      <span className="flex min-w-0 items-center gap-3">
        <span
          aria-hidden="true"
          className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-[var(--border-strong)]"
        >
          {selected ? (
            <span className="h-2 w-2 rounded-full bg-[var(--accent)]" />
          ) : null}
        </span>
        <span className="min-w-0">
          <span className="block font-mono text-sm text-[var(--text-primary)]">
            {model.name}
          </span>
          <span className="mt-0.5 block text-xs text-[var(--text-secondary)]">
            {model.sizeLabel}
          </span>
          <span className="mt-2 flex flex-wrap gap-1">
            {model.capabilities.map((capability) => (
              <span
                key={capability}
                className="rounded bg-[var(--bg)] px-2 py-0.5 text-[10px] text-[var(--text-secondary)]"
              >
                {capability.toUpperCase()}
              </span>
            ))}
          </span>
        </span>
      </span>
      {recommended ? (
        <span className="shrink-0 text-xs font-medium text-[var(--accent)]">
          {t("settings.recommended")}
        </span>
      ) : badge ? (
        <Pill variant={badge.variant}>{badge.label}</Pill>
      ) : null}
    </button>
  );
}
