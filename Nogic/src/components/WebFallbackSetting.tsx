import { useTranslation } from "react-i18next";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { SettingsToggle } from "./SettingsToggle.tsx";

export function WebFallbackSetting() {
  const { t } = useTranslation();
  const {
    web_fallback_enabled,
    setWebFallbackEnabled,
    settingsLoaded,
  } = useSettings();

  return (
    <SettingsToggle
      label={t("settings.webFallback")}
      description={t("settings.webFallbackDescription")}
      checked={web_fallback_enabled}
      onChange={setWebFallbackEnabled}
      disabled={!settingsLoaded}
    />
  );
}
