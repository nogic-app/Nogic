import { useSettings } from "@/contexts/SettingsContext.tsx";
import { useTranslation } from "react-i18next";
import { hasTranslationLocale } from "@/i18n.ts";
import { LANGUAGE_GROUPS, LANGUAGE_OPTIONS } from "@/contexts/settingsSchema.ts";
import { Section } from "./SettingsSection.tsx";

export function SettingsLanguageSection() {
  const { language, setLanguage } = useSettings();
  const { t } = useTranslation();

  return (
    <Section title={t("settings.language")} description={t("settings.chooseLanguage", "Choose the language for the interface.")}>
      <label
        htmlFor="settings-language"
        className="mb-2 block text-sm font-semibold text-[var(--text-primary)]"
      >
        {t("settings.language")}
      </label>
      <select
        id="settings-language"
        aria-label={t("settings.language")}
        value={language}
        onChange={(event) => setLanguage(event.target.value)}
        className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sm text-[var(--text-primary)] transition-colors focus:border-[var(--accent)] focus:outline-none"
      >
        {LANGUAGE_GROUPS.map((group) => (
          <optgroup
            key={group}
            label={t(`settings.languageGroups.${group}`)}
          >
            {LANGUAGE_OPTIONS.filter((option) => option.group === group).map(
              (option) => (
                <option key={option.code} value={option.label}>
                  {option.label}
                  {!hasTranslationLocale(option.code)
                    ? ` — ${t("settings.translationMissing")}`
                    : ""}
                </option>
              ),
            )}
          </optgroup>
        ))}
      </select>
    </Section>
  );
}
