import { ChevronLeft, ChevronRight } from "lucide-react";
import { useTranslation } from "react-i18next";

export interface BranchNavigationProps {
  current: number;
  total: number;
  onPrevious: () => void;
  onNext: () => void;
}

export function BranchNavigation({
  current,
  total,
  onPrevious,
  onNext,
}: BranchNavigationProps) {
  const { t } = useTranslation();
  return (
    <div className="mt-1 flex items-center justify-end gap-1 text-meta text-[var(--text-secondary)]">
      <button
        type="button"
        aria-label={t("chat.previousBranch")}
        title={t("chat.previousBranch")}
        disabled={current === 1}
        onClick={onPrevious}
        className="rounded p-0.5 hover:bg-[var(--bg-muted)] disabled:opacity-40"
      >
        <ChevronLeft size={14} aria-hidden="true" />
      </button>
      <span aria-live="polite">
        {current} / {total}
      </span>
      <button
        type="button"
        aria-label={t("chat.nextBranch")}
        title={t("chat.nextBranch")}
        disabled={current === total}
        onClick={onNext}
        className="rounded p-0.5 hover:bg-[var(--bg-muted)] disabled:opacity-40"
      >
        <ChevronRight size={14} aria-hidden="true" />
      </button>
    </div>
  );
}
