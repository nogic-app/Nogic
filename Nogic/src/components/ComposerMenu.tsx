import { useEffect, useRef, useState } from "react";
import {
  FileSpreadsheet,
  FileText,
  FileType,
  Paperclip,
  Presentation,
  type LucideIcon,
} from "lucide-react";
import { useTranslation } from "react-i18next";

type SkillTag = "pdf" | "word" | "excel" | "pptx";

interface ComposerMenuProps {
  attachLabel: string;
  onAttachFile: () => void;
  onSelectSkill: (skill: SkillTag) => void;
}

const SKILL_ACTIONS: ReadonlyArray<{
  skill: SkillTag;
  label: string;
  icon: LucideIcon;
}> = [
  { skill: "pdf", label: "Generate PDF", icon: FileText },
  { skill: "word", label: "Generate Word", icon: FileType },
  { skill: "pptx", label: "Generate PPTX", icon: Presentation },
  { skill: "excel", label: "Generate Excel", icon: FileSpreadsheet },
];

const menuItemClass =
  "flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-sec hover:bg-[var(--bg-muted)] hover:text-primary";

function SkillAction({
  skill,
  label,
  icon: Icon,
  onSelect,
}: {
  skill: SkillTag;
  label: string;
  icon: LucideIcon;
  onSelect: (skill: SkillTag) => void;
}) {
  return (
    <button
      type="button"
      role="menuitem"
      className={menuItemClass}
      onClick={() => onSelect(skill)}
    >
      <Icon size={14} aria-hidden="true" />
      {label}
    </button>
  );
}

export function ComposerMenu({
  attachLabel,
  onAttachFile,
  onSelectSkill,
}: ComposerMenuProps) {
  const { t } = useTranslation();
  const menuRef = useRef<HTMLDivElement>(null);
  const [isOpen, setIsOpen] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    const onPointerDown = (event: PointerEvent) => {
      if (!menuRef.current?.contains(event.target as Node)) setIsOpen(false);
    };
    const onKeyDown = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") setIsOpen(false);
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [isOpen]);

  const selectSkill = (skill: SkillTag) => {
    setIsOpen(false);
    onSelectSkill(skill);
  };

  return (
    <div ref={menuRef} className="relative shrink-0">
      <button
        type="button"
        aria-label={attachLabel}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        onClick={() => setIsOpen((open) => !open)}
        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-secondary transition-colors hover:bg-[var(--bg-muted)] hover:text-primary"
      >
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <path d="M8 3v10M3 8h10" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      </button>
      {isOpen && (
        <div
          role="menu"
          aria-label={t("composer.skills")}
          className="absolute bottom-full start-0 z-20 mb-2 w-64 rounded-md border border-border bg-[var(--bg-elevated)] p-1 shadow-[0_1px_2px_rgba(0,0,0,0.04)]"
        >
          <button
            type="button"
            role="menuitem"
            className={menuItemClass}
            onClick={() => {
              setIsOpen(false);
              onAttachFile();
            }}
          >
            <Paperclip size={14} aria-hidden="true" />
            {t("composer.addFile")}
          </button>
          <div role="separator" className="my-1 border-t border-border" />
          <p className="px-2 pb-1 pt-1 text-meta uppercase tracking-wide text-tertiary">
            {t("composer.skills")}
          </p>
          {SKILL_ACTIONS.map((action) => (
            <SkillAction
              key={action.skill}
              {...action}
              onSelect={selectSkill}
            />
          ))}
        </div>
      )}
    </div>
  );
}
