import { useEffect, useMemo, useState } from "react";
import { X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { ComboCard } from "@/components/ComboCard.tsx";
import {
  COMBOS,
  type ComboPreset,
  type HardwareTier,
  type WorkerAssignment,
} from "@/data/combos.ts";

interface CombosModalProps {
  isOpen: boolean;
  onClose: () => void;
  onApplyCombo: (combo: ComboPreset) => void;
  currentWorkers: WorkerAssignment;
  installedModels: string[];
  unavailableModels?: string[];
  isApplying?: boolean;
}

const TIER_ORDER: readonly HardwareTier[] = [
  "cpu",
  "4gb",
  "6gb",
  "8gb",
  "12gb",
  "16gb",
];

const TIER_HEADINGS: Record<HardwareTier, string> = {
  cpu: "CPU",
  "4gb": "4GB",
  "6gb": "6GB",
  "8gb": "8GB",
  "12gb": "12GB",
  "16gb": "16GB",
};

function matchesSearch(combo: ComboPreset, query: string): boolean {
  if (!query) return true;
  if (combo.name.toLocaleLowerCase().includes(query)) return true;
  return Object.values(combo.workers).some(
    (model) => model !== null && model.toLocaleLowerCase().includes(query),
  );
}

export function CombosModal({
  isOpen,
  onClose,
  onApplyCombo,
  currentWorkers,
  installedModels,
  unavailableModels = [],
  isApplying = false,
}: CombosModalProps) {
  const { t } = useTranslation();
  const [search, setSearch] = useState("");

  useEffect(() => {
    if (isOpen) setSearch("");
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  const query = search.trim().toLocaleLowerCase();
  const visibleCombos = useMemo(
    () => COMBOS.filter((combo) => matchesSearch(combo, query)),
    [query],
  );
  const tierGroups = useMemo(
    () =>
      TIER_ORDER.map((tier) => ({
        tier,
        combos: visibleCombos.filter((combo) => combo.tier === tier),
      })).filter((group) => group.combos.length > 0),
    [visibleCombos],
  );

  if (!isOpen) return null;

  const renderCard = (combo: ComboPreset) => (
    <ComboCard
      key={combo.id}
      combo={combo}
      installedModels={installedModels}
      currentWorkers={currentWorkers}
      unavailableModels={unavailableModels}
      isApplying={isApplying}
      onApply={onApplyCombo}
    />
  );

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center bg-[var(--overlay)] backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="combos-modal-title"
        className="flex h-[80vh] w-[90vw] max-w-5xl flex-col overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--bg)] shadow-xl"
      >
        <header className="border-b border-[var(--border)] p-5">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0">
              <h2
                id="combos-modal-title"
                className="text-lg font-semibold text-[var(--text-primary)]"
              >
                {t("settings.combos.modalTitle")}
              </h2>
              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                {t("settings.combos.modalSubtitle")}
              </p>
            </div>
            <button
              type="button"
              aria-label={t("settings.close")}
              onClick={onClose}
              className="sidebar-icon-button shrink-0 rounded-md p-1"
            >
              <X size={18} aria-hidden="true" />
            </button>
          </div>
          <input
            type="search"
            autoFocus
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t("settings.combos.searchPlaceholder")}
            aria-label={t("settings.combos.searchPlaceholder")}
            className="mt-4 w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:border-[var(--accent)] focus:outline-none"
          />
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto p-6">
          {visibleCombos.length === 0 ? (
            <p className="py-8 text-center text-sm text-[var(--text-secondary)]">
              {t("settings.combos.noMatches")}
            </p>
          ) : query ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {visibleCombos.map(renderCard)}
            </div>
          ) : (
            tierGroups.map((group) => (
              <div key={group.tier}>
                <h3 className="mb-3 mt-6 text-xs font-semibold uppercase tracking-wider text-[var(--text-tertiary)] first:mt-0">
                  {TIER_HEADINGS[group.tier]}
                </h3>
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {group.combos.map(renderCard)}
                </div>
              </div>
            ))
          )}
        </div>

        <footer className="flex justify-end border-t border-[var(--border)] p-5">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-[var(--border)] px-3 py-2 text-sec text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
          >
            {t("settings.close")}
          </button>
        </footer>
      </section>
    </div>
  );
}
