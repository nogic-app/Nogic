import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";
import { SettingsGeneral } from "./SettingsGeneral.tsx";
import { SettingsModels } from "./SettingsModels.tsx";
import { SettingsMemory } from "./SettingsMemory.tsx";
import { SettingsAdvanced } from "./SettingsAdvanced.tsx";
import { SettingsAbout } from "./SettingsAbout.tsx";
import { SettingsUsage } from "./SettingsUsage.tsx";
import { SettingsLibrary } from "./SettingsLibrary.tsx";
import { ErrorBoundary } from "./ErrorBoundary.tsx";
import { useTranslation } from "react-i18next";

export type SettingsTab =
  | "general"
  | "models"
  | "usage"
  | "library"
  | "memory"
  | "advanced"
  | "about";

const TABS: ReadonlyArray<SettingsTab> = [
  "general",
  "models",
  "usage",
  "library",
  "memory",
  "advanced",
  "about",
];

export interface SettingsModalProps {
  open: boolean;
  onClose: () => void;
  /** Tab shown when the modal opens. */
  initialTab?: SettingsTab;
  onOpenChangelog?: () => void;
}

/**
 * Settings is a fixed, non-draggable modal over the workspace. It is
 * deliberately not a route: the main window stays where it is and closing
 * the modal returns the user to the chat they were in.
 */
export function SettingsModal({
  open,
  onClose,
  initialTab = "general",
  onOpenChangelog,
}: SettingsModalProps) {
  const { t } = useTranslation();
  const [activeTab, setActiveTab] = useState<SettingsTab>(initialTab);

  useEffect(() => {
    if (open) setActiveTab(initialTab);
  }, [open, initialTab]);

  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const activeLabel = t(`settings.${activeTab}`);

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center bg-[var(--overlay)] backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("settings.title")}
        className="flex h-[83.333vh] w-[72vw] max-w-5xl overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg)] shadow-quiet"
      >
        <nav
          aria-label="Settings sections"
          className="flex w-1/4 shrink-0 flex-col border-e border-[var(--border)] bg-[var(--bg-side)] p-3"
        >
          <h2 className="mb-4 px-3 text-lg font-semibold text-[var(--text-primary)]">
            {t("settings.title")}
          </h2>
          <ul className="flex flex-col gap-1">
            {TABS.map((tab) => (
              <li key={tab}>
                <button
                  type="button"
                  aria-current={activeTab === tab ? "page" : undefined}
                  onClick={() => setActiveTab(tab)}
                  className={cn(
                    "flex w-full items-center rounded-lg px-3 py-2 text-start text-sm text-[var(--text-secondary)] transition-colors duration-[120ms]",
                    activeTab === tab
                      ? "bg-[var(--accent-subtle)] font-medium text-[var(--accent)]"
                      : "hover:bg-[var(--bg-muted)]/50 hover:text-[var(--text-primary)]",
                  )}
                >
                  <span>{t(`settings.${tab}`)}</span>
                </button>
              </li>
            ))}
          </ul>
        </nav>

        <div
          id="settings-content"
          className="relative min-h-0 min-w-0 flex-1 overflow-y-auto bg-[var(--bg)]"
        >
          <button
            type="button"
            aria-label={t("settings.close")}
            title={t("settings.close")}
            onClick={onClose}
            className="sidebar-icon-button absolute right-6 top-4 rounded-md p-1"
          >
            <X size={18} aria-hidden="true" />
          </button>
          <h2 className="sticky top-0 z-10 mb-0 flex h-[60px] items-center border-b border-[var(--border)] bg-[var(--bg)] px-6 pr-14 text-lg font-semibold text-[var(--text-primary)]">
            {activeLabel}
          </h2>
          <div className="p-6">
            <ErrorBoundary>
              {activeTab === "general" ? <SettingsGeneral /> : null}
              {activeTab === "models" ? <SettingsModels /> : null}
              {activeTab === "usage" ? <SettingsUsage /> : null}
              {activeTab === "library" ? <SettingsLibrary /> : null}
              {activeTab === "memory" ? <SettingsMemory /> : null}
              {activeTab === "advanced" ? <SettingsAdvanced /> : null}
              {activeTab === "about" ? <SettingsAbout onOpenChangelog={onOpenChangelog} /> : null}
            </ErrorBoundary>
          </div>
        </div>
      </div>
    </div>
  );
}
