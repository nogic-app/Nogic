import { useEffect, useState } from "react";
import { disable, enable, isEnabled } from "@tauri-apps/plugin-autostart";
import { cn } from "@/lib/utils";
import { SettingsToggle } from "./SettingsToggle.tsx";
import { SettingsNogicBrain } from "./SettingsNogicBrain.tsx";
import { SettingsAppearanceSection } from "./SettingsAppearanceSection.tsx";
import { SettingsLanguageSection } from "./SettingsLanguageSection.tsx";
import { SettingsRegionSection } from "./SettingsRegionSection.tsx";
import { Section, ToggleGroup } from "./SettingsSection.tsx";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { useTranslation } from "react-i18next";

const SHORTCUTS = [
  { key: "newChat", keys: ["Ctrl", "N"] },
  { key: "newProject", keys: ["Ctrl", "Shift", "N"] },
  { key: "search", keys: ["Ctrl", "K"] },
  { key: "focusComposer", keys: ["Ctrl", "L"] },
  { key: "openSettings", keys: ["Ctrl", ","] },
] as const;

export function SettingsGeneral() {
  const {
    showSources,
    setShowSources,
    sendWithEnter,
    setSendWithEnter,
    enableShortcuts,
    setEnableShortcuts,
    persona,
    setPersona,
  } = useSettings();
  const { t } = useTranslation();
  const [launchOnStartup, setLaunchOnStartup] = useState(false);

  useEffect(() => {
    let cancelled = false;
    void isEnabled()
      .then((enabled) => {
        if (!cancelled) setLaunchOnStartup(enabled);
      })
      .catch((error: unknown) => {
        console.error("Could not read the startup setting.", error);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const toggleStartup = async (enabled: boolean) => {
    setLaunchOnStartup(enabled);
    try {
      if (enabled) {
        await enable();
      } else {
        await disable();
      }
    } catch (error) {
      console.error("Could not update the startup setting.", error);
      setLaunchOnStartup(!enabled);
    }
  };

  return (
    <div>
      <SettingsAppearanceSection />

      <Section
        title={t("settings.aiPersona")}
        description={t("settings.aiPersonaDesc")}
      >
        <label
          htmlFor="settings-persona"
          className="sr-only"
        >
          {t("settings.aiPersona")}
        </label>
        <textarea
          id="settings-persona"
          rows={3}
          value={persona}
          onChange={(event) => setPersona(event.target.value)}
          placeholder={t("settings.aiPersonaPlaceholder")}
          className="w-full resize-y rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sm text-[var(--text-primary)] transition-colors placeholder:text-[var(--text-tertiary)] focus:border-[var(--accent)] focus:outline-none"
        />
        <button
          type="button"
          onClick={() => setPersona("")}
          className="mt-1 block text-meta text-[var(--accent)] hover:text-[var(--text-primary)]"
        >
          {t("settings.resetToDefault")}
        </button>
      </Section>

      <SettingsNogicBrain />

      <SettingsLanguageSection />

      <SettingsRegionSection />

      <Section title={t("settings.answers")}>
        <ToggleGroup>
          <SettingsToggle
            label={t("settings.showSources")}
            checked={showSources}
            onChange={setShowSources}
          />
          <SettingsToggle
            label={t("settings.sendWithEnter")}
            checked={sendWithEnter}
            onChange={setSendWithEnter}
          />
        </ToggleGroup>
      </Section>

      <Section title={t("settings.keyboardShortcuts")}>
        <ToggleGroup>
          <SettingsToggle
            label={t("settings.enableShortcuts")}
            checked={enableShortcuts}
            onChange={setEnableShortcuts}
          />
        </ToggleGroup>
        <ul
          aria-disabled={!enableShortcuts}
          className={cn(
            "mt-3 space-y-2 transition-opacity duration-[120ms]",
            !enableShortcuts && "opacity-40",
          )}
        >
          {SHORTCUTS.map((shortcut) => (
            <li
              key={shortcut.key}
              className="flex items-center justify-between gap-4 text-sec"
            >
              <span className="text-[var(--text-secondary)]">
                {t(`settings.${shortcut.key}`)}
              </span>
              <span className="flex items-center gap-1">
                {shortcut.keys.map((key) => (
                  <kbd
                    key={key}
                    className="rounded border border-[var(--border)] bg-[var(--bg-muted)] px-1.5 py-0.5 font-mono text-meta text-[var(--text-secondary)]"
                  >
                    {key}
                  </kbd>
                ))}
              </span>
            </li>
          ))}
        </ul>
      </Section>

      <Section title={t("settings.startup")}>
        <ToggleGroup>
          <SettingsToggle
            label={t("settings.launchOnStartup")}
            checked={launchOnStartup}
            onChange={(enabled) => void toggleStartup(enabled)}
          />
        </ToggleGroup>
      </Section>
    </div>
  );
}
