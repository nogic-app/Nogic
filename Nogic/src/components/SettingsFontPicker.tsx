import { useTranslation } from "react-i18next";
import { UI_FONT_OPTIONS, useSettings } from "@/contexts/SettingsContext.tsx";

/** Bundled OFL typeface selector for Settings → General. */
export function SettingsFontPicker() {
  const { ui_font, setUiFont, settingsLoaded } = useSettings();
  const { t } = useTranslation();

  return (
    <div>
      <label
        htmlFor="settings-ui-font"
        className="mb-2 mt-6 block text-sm font-semibold text-[var(--text-primary)]"
      >
        {t("settings.uiFont", "UI Font")}
      </label>
      <p className="mb-3 text-sm text-[var(--text-secondary)]">
        {t(
          "settings.uiFontDescription",
          "Choose the typeface used across the interface.",
        )}
      </p>
      <select
        id="settings-ui-font"
        value={ui_font}
        onChange={(event) => setUiFont(event.target.value)}
        disabled={!settingsLoaded}
        className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sm text-[var(--text-primary)] transition-colors focus:border-[var(--accent)] focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
      >
        {UI_FONT_OPTIONS.map((font) => (
          <option key={font} value={font}>
            {font}
          </option>
        ))}
      </select>
    </div>
  );
}
