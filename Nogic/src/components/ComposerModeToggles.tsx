import { Globe, Layers } from "lucide-react";
import { useTranslation } from "react-i18next";

interface ComposerModeTogglesProps {
  supportsThinking: boolean;
  isDeepThink: boolean;
  onDeepThinkChange: (active: boolean) => void;
  isWeb: boolean;
  onWebChange: (active: boolean) => void;
}

const TOGGLE_BASE =
  "flex h-8 items-center gap-1.5 rounded-full border px-2.5 text-sec transition-colors";
const TOGGLE_INACTIVE =
  "border-[var(--border)] bg-[var(--bg-muted)] text-secondary hover:text-primary";
const TOGGLE_ACTIVE =
  "border-[var(--accent)] bg-[var(--accent-subtle)] text-[var(--accent)]";

function toggleClass(active: boolean): string {
  return `${TOGGLE_BASE} ${active ? TOGGLE_ACTIVE : TOGGLE_INACTIVE}`;
}

export function ComposerModeToggles({
  supportsThinking,
  isDeepThink,
  onDeepThinkChange,
  isWeb,
  onWebChange,
}: ComposerModeTogglesProps) {
  const { t } = useTranslation();
  return (
    <>
      <button
        type="button"
        aria-label={t("composer.deepThink")}
        aria-pressed={supportsThinking && isDeepThink}
        disabled={!supportsThinking}
        title={
          supportsThinking
            ? undefined
            : t("composer.reasoningUnsupported")
        }
        onClick={() => onDeepThinkChange(!isDeepThink)}
        className={`${toggleClass(supportsThinking && isDeepThink)} disabled:cursor-not-allowed disabled:opacity-50`}
      >
        <Layers size={14} aria-hidden="true" />
        {t("composer.deepThink")}
      </button>
      <button
        type="button"
        aria-label={t("composer.webSearch")}
        aria-pressed={isWeb}
        onClick={() => onWebChange(!isWeb)}
        className={toggleClass(isWeb)}
      >
        <Globe size={14} aria-hidden="true" />
        {t("composer.web")}
      </button>
    </>
  );
}
