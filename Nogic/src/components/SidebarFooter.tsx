import { Leaf, Settings } from "lucide-react";
import { useTranslation } from "react-i18next";
import { SidebarUsageWidget } from "./SidebarUsageWidget.tsx";

interface SidebarFooterProps {
  isOpen: boolean;
  learningActive: boolean;
  userName: string;
  onOpenUsage: () => void;
  onOpenSettings: () => void;
}

export function SidebarFooter({
  isOpen,
  learningActive,
  userName,
  onOpenUsage,
  onOpenSettings,
}: SidebarFooterProps) {
  const { t } = useTranslation();
  const displayName = userName.trim() || "User";

  return (
    <div
      className={`mt-auto p-3 ${
        isOpen
          ? "flex flex-col gap-3"
          : "flex items-center justify-center gap-2"
      }`}
    >
      {isOpen ? (
        <>
          {learningActive && (
            <div
              role="status"
              className="mb-2 flex items-center gap-2 rounded-lg bg-[var(--accent-subtle)] px-3 py-2 text-xs animate-pulse"
            >
              <Leaf
                className="h-4 w-4 shrink-0 text-[var(--accent)]"
                aria-hidden="true"
              />
              <span className="text-[var(--accent)]">
                {t("sidebar.synthesizingKnowledge")}
              </span>
            </div>
          )}
          <SidebarUsageWidget onOpenUsage={onOpenUsage} />
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span
                title={userName}
                className="flex h-6 w-6 items-center justify-center rounded-full bg-[var(--accent-subtle)] text-xs font-bold text-[var(--accent)]"
              >
                {displayName.charAt(0).toUpperCase()}
              </span>
              <span className="text-sm font-medium text-[var(--text-primary)]">
                {displayName}
              </span>
            </div>
            <button
              type="button"
              aria-label={t("sidebar.settings")}
              title={t("sidebar.settings")}
              className="rounded-md p-1 text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--focus)]"
              onClick={onOpenSettings}
            >
              <Settings size={18} aria-hidden="true" />
            </button>
          </div>
        </>
      ) : (
        <>
          {learningActive && (
            <span title={t("sidebar.synthesizingKnowledge")}>
              <Leaf
                size={14}
                aria-label={t("sidebar.synthesizingKnowledge")}
                className="animate-pulse text-[var(--accent)]"
              />
            </span>
          )}
          <button
            type="button"
            aria-label={t("sidebar.settings")}
            title={t("sidebar.settings")}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[var(--accent-subtle)] text-xs font-medium text-[var(--accent)] transition-colors hover:bg-[var(--bg-muted)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--focus)]"
            onClick={onOpenSettings}
          >
            {userName.trim()
              ? userName
                  .trim()
                  .split(/\s+/)
                  .slice(0, 2)
                  .map((part) => part[0])
                  .join("")
                  .toUpperCase()
              : "ME"}
          </button>
        </>
      )}
    </div>
  );
}
