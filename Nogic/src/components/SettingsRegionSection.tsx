import { useState } from "react";
import { useTranslation } from "react-i18next";
import countries from "i18n-iso-countries";
import en from "i18n-iso-countries/langs/en.json";
import { useSettings } from "@/contexts/SettingsContext";
import { Section } from "./SettingsSection";
import { Button } from "./ui/button";
import { RegionConfirmDialog } from "./RegionConfirmDialog";

countries.registerLocale(en);

export function SettingsRegionSection() {
  const { t, i18n } = useTranslation();
  const { default_region: regionSetting, default_city: citySetting,
    setDefaultRegion, setDefaultCity } = useSettings();
  const [open, setOpen] = useState(false);

  const lang = (i18n.language || "en").split("-")[0];
  const region = regionSetting || "";
  const city = citySetting || "";
  const countryName = region ? (countries.getName(region, lang) || region) : "";

  const display = region && city
    ? `${countryName} · ${city}`
    : region
      ? `${countryName} · —`
      : t("settings.regionNotSet");

  const handleConfirm = (newRegion: string, newCity: string) => {
    setDefaultRegion(newRegion);
    setDefaultCity(newCity);
    setOpen(false);
  };

  return (
    <Section title={t("settings.regionTitle")} description={t("settings.regionDescription")}>
      <div className="flex items-center justify-between">
        <span className="text-sec text-[var(--text-primary)]">{display}</span>
        <Button variant="outline" onClick={() => setOpen(true)}>
          {region ? t("settings.regionChange") : t("settings.regionDetect")}
        </Button>
      </div>
      {open && (
        <RegionConfirmDialog
          mode="settings"
          currentRegion={region}
          currentCity={city}
          onConfirm={handleConfirm}
          onCancel={() => setOpen(false)}
        />
      )}
    </Section>
  );
}
