import { X } from "lucide-react";
import { useEffect } from "react";
import { Button } from "./ui/button.tsx";
import { useTranslation } from "react-i18next";

export const CURRENT_APP_VERSION = "1.3.0";

interface ChangelogModalProps {
  open: boolean;
  onClose: () => void;
}

export function ChangelogModal({ open, onClose }: ChangelogModalProps) {
  const { t } = useTranslation();
  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose, open]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[110] flex items-center justify-center bg-black/50 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="changelog-title"
        className="w-full max-w-lg rounded-xl bg-[var(--bg)] p-6 shadow-xl"
      >
        <div className="flex items-center justify-between">
          <h2 id="changelog-title" className="text-title font-medium text-[var(--text-primary)]">
            What's New in v1.3.0
          </h2>
          <button type="button" aria-label="Close" onClick={onClose} className="sidebar-icon-button rounded-md p-1">
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        <ul className="mt-5 list-disc space-y-2 ps-5 text-sec text-[var(--text-secondary)]">
          <li>New brand identity: logo, palette, typography, and refreshed Sidebar, Workspace, Composer, Settings, Onboarding, Welcome, and PDF viewer</li>
          <li>Bundled open-source UI fonts with a font picker in Settings → General</li>
          <li>Seven-worker architecture — Supervisor, Router, Librarian, Architect, Judge, Scout, Scribe — with a unified worker manager and Model Advisor combos</li>
          <li>Live Nogic Pipeline Trace shows each worker's steps while the answer streams</li>
          <li>Four document formats — PPTX, PDF, Word, Excel — with 20 templates per format, charts, plant cards, and Wikimedia photos with attribution</li>
          <li>Invisible intelligence: live weather (Open-Meteo), plant biodiversity (GBIF), and site analysis with a walkability score (OSMnx)</li>
          <li>18 languages with right-to-left layout for Arabic and Persian</li>
          <li>Calm structured errors, rotating daily logs, GitHub release check, and user-initiated diagnostics</li>
          <li>Law library: Improved indexing and Arabic article detection for user-uploaded documents</li>
          <li>Nogic Brain (background learning) is opt-in — off by default for now; enable it in Settings → General</li>
        </ul>
        <div className="mt-6 flex justify-end">
          <Button onClick={onClose}>{t("changelog.gotIt")}</Button>
        </div>
      </div>
    </div>
  );
}
