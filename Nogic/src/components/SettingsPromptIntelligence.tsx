import { useTranslation } from "react-i18next";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { SettingsPromptLibrary } from "./SettingsPromptLibrary.tsx";
import { SettingsToggle } from "./SettingsToggle.tsx";

export function SettingsPromptIntelligence() {
  const { t } = useTranslation();
  const {
    auto_save_prompts,
    setAutoSavePrompts,
    semantic_auto_save,
    setSemanticAutoSave,
    settingsLoaded,
  } = useSettings();

  return (
    <section className="mt-6">
      <h3 className="mb-2 text-sm font-semibold text-[var(--text-primary)]">
        {t("settings.promptIntelligence")}
      </h3>
      <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] px-4">
        <SettingsToggle
          label={t("settings.autoSaveFrequentPrompts")}
          checked={auto_save_prompts}
          onChange={setAutoSavePrompts}
          disabled={!settingsLoaded}
        />
        <div className="border-t border-[var(--border)]">
          <SettingsToggle
            label={t("settings.semanticPromptMatching")}
            description={t("settings.semanticPromptMatchingDescription")}
            checked={semantic_auto_save}
            onChange={setSemanticAutoSave}
            disabled={!settingsLoaded}
          />
        </div>
      </div>
      <SettingsPromptLibrary />
    </section>
  );
}
