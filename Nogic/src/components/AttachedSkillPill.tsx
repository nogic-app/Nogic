import {
  FileSpreadsheet,
  FileText,
  FileType,
  Presentation,
  X,
} from "lucide-react";
import type { SkillTag } from "./Composer.tsx";

interface AttachedSkillPillProps {
  skill: SkillTag;
  onRemove: () => void;
}

export function AttachedSkillPill({
  skill,
  onRemove,
}: AttachedSkillPillProps) {
  const icon = skill === "pdf"
    ? <FileText size={16} />
    : skill === "word"
      ? <FileType size={16} />
      : skill === "pptx"
        ? <Presentation size={16} />
        : <FileSpreadsheet size={16} />;
  const label = skill === "pdf"
    ? "PDF report"
    : skill === "word"
      ? "Word document"
      : skill === "pptx"
        ? "Presentation deck"
        : "Excel document";

  return (
    <div className="flex px-4 pt-3">
      <div className="flex items-center gap-2 rounded-md border border-[var(--border)] bg-[var(--bg-muted)] px-2.5 py-2 text-[var(--text-primary)]">
        <span aria-hidden="true">{icon}</span>
        <span className="text-sec font-medium">
          {label}
        </span>
        <button
          type="button"
          aria-label="Remove document skill"
          onClick={onRemove}
          className="rounded p-0.5 text-tertiary hover:bg-[var(--bg-elevated)] hover:text-primary"
        >
          <X size={14} aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
