import { cn } from "@/lib/utils";
import { useSettings, type Theme } from "@/contexts/SettingsContext.tsx";
import { useTranslation } from "react-i18next";
import { Section } from "./SettingsSection.tsx";
import { SettingsFontPicker } from "./SettingsFontPicker.tsx";

const THEMES: ReadonlyArray<{ value: Theme; key: string }> = [
  { value: "system", key: "windowsTheme" },
  { value: "light", key: "light" },
  { value: "dark", key: "dark" },
];

export function SettingsAppearanceSection() {
  const {
    theme,
    setTheme,
    default_location,
    setDefaultLocation,
    userName,
    setUserName,
  } = useSettings();
  const { t } = useTranslation();

  return (
    <Section title={t("settings.appearance")} description={t("settings.appearanceDescription")}>
      <div
        role="group"
        aria-label="Appearance"
        className="flex w-full rounded-lg border border-[var(--border)] bg-[var(--bg-side)] p-0.5"
      >
        {THEMES.map((option) => (
          <button
            key={option.value}
            type="button"
            aria-pressed={theme === option.value}
            onClick={() => setTheme(option.value)}
            className={cn(
              "shrink-0 cursor-pointer rounded-md border border-transparent px-4 py-1.5 text-sm text-[var(--text-secondary)] transition-colors duration-[120ms]",
              theme === option.value
                ? "border-[var(--border-strong)] bg-[var(--bg-elevated)] font-medium text-[var(--text-primary)]"
                : "hover:text-[var(--text-primary)]",
            )}
          >
            {t(`settings.${option.key}`)}
          </button>
        ))}
      </div>
      <div>
        <label
          htmlFor="settings-user-name"
          className="mb-2 mt-6 block text-sm font-semibold text-[var(--text-primary)]"
        >
          {t("settings.yourName")}
        </label>
        <p className="mb-3 text-sm text-[var(--text-secondary)]">
          {t("settings.yourNameDescription")}
        </p>
        <input
          id="settings-user-name"
          type="text"
          value={userName}
          onChange={(event) => setUserName(event.target.value)}
          className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sm text-[var(--text-primary)] transition-colors focus:border-[var(--accent)] focus:outline-none"
        />
      </div>
      <SettingsFontPicker />
      <div>
        <label
          htmlFor="settings-default-location"
          className="mb-2 mt-6 block text-sm font-semibold text-[var(--text-primary)]"
        >
          {t("settings.defaultLocation")}
        </label>
        <p className="mb-3 text-sm text-[var(--text-secondary)]">
          {t("settings.defaultLocationDescription")}
        </p>
        <input
          id="settings-default-location"
          type="text"
          value={default_location}
          onChange={(event) => setDefaultLocation(event.target.value)}
          className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sm text-[var(--text-primary)] transition-colors focus:border-[var(--accent)] focus:outline-none"
        />
      </div>
    </Section>
  );
}
