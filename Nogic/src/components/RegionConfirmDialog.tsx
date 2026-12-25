import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import countries from "i18n-iso-countries";
import en from "i18n-iso-countries/langs/en.json";
import fr from "i18n-iso-countries/langs/fr.json";
import ar from "i18n-iso-countries/langs/ar.json";
import es from "i18n-iso-countries/langs/es.json";
import pt from "i18n-iso-countries/langs/pt.json";
import de from "i18n-iso-countries/langs/de.json";
import it from "i18n-iso-countries/langs/it.json";
import nl from "i18n-iso-countries/langs/nl.json";
import ru from "i18n-iso-countries/langs/ru.json";
import tr from "i18n-iso-countries/langs/tr.json";
import ja from "i18n-iso-countries/langs/ja.json";
import ko from "i18n-iso-countries/langs/ko.json";
import zh from "i18n-iso-countries/langs/zh.json";
import hi from "i18n-iso-countries/langs/hi.json";
import id from "i18n-iso-countries/langs/id.json";
import fa from "i18n-iso-countries/langs/fa.json";
import pl from "i18n-iso-countries/langs/pl.json";
import vi from "i18n-iso-countries/langs/vi.json";
import { requestSidecar } from "@/sidecarRequest";
import { Button } from "./ui/button";

countries.registerLocale(en);
countries.registerLocale(fr);
countries.registerLocale(ar);
countries.registerLocale(es);
countries.registerLocale(pt);
countries.registerLocale(de);
countries.registerLocale(it);
countries.registerLocale(nl);
countries.registerLocale(ru);
countries.registerLocale(tr);
countries.registerLocale(ja);
countries.registerLocale(ko);
countries.registerLocale(zh);
countries.registerLocale(hi);
countries.registerLocale(id);
countries.registerLocale(fa);
countries.registerLocale(pl);
countries.registerLocale(vi);

interface DetectResponse {
  status: "match" | "conflict" | "timezone_only" | "locale_only" | "unknown";
  region: string;
  suggested_city: string;
  alternate_region: string;
  alternate_suggested_city: string;
  source: "timezone+locale" | "timezone" | "locale" | "none";
}

interface RegionConfirmDialogProps {
  mode: "onboarding" | "settings";
  currentRegion?: string;
  currentCity?: string;
  onConfirm: (region: string, city: string) => void;
  onSkip?: () => void;
  onCancel?: () => void;
}

function isDetectResponse(value: unknown): value is DetectResponse {
  if (!value || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  return typeof record.status === "string"
    && typeof record.region === "string"
    && typeof record.suggested_city === "string";
}

export function RegionConfirmDialog({
  mode,
  currentRegion = "",
  currentCity = "",
  onConfirm,
  onSkip,
  onCancel,
}: RegionConfirmDialogProps) {
  const { t, i18n } = useTranslation();
  const [detected, setDetected] = useState<DetectResponse | null>(null);
  const [region, setRegion] = useState(currentRegion);
  const [city, setCity] = useState(currentCity);
  const [showCountry, setShowCountry] = useState(mode === "settings");

  const lang = (i18n.language || "en").split("-")[0];
  const countryName = (iso: string) => countries.getName(iso, lang) || iso;

  const countryOptions = useMemo(
    () => Object.entries(countries.getNames(lang))
      .map(([code, name]) => ({ code, name }))
      .sort((a, b) => a.name.localeCompare(b.name)),
    [lang],
  );

  useEffect(() => {
    if (mode !== "onboarding") return;
    requestSidecar<DetectResponse>("detect_region", {}, isDetectResponse).then((res) => {
      if (!res) return;
      setDetected(res);
      setRegion(res.region);
      setCity(res.suggested_city || currentCity);
    }).catch(() => setDetected(null));
  }, [mode, currentCity]);

  const detectFromSystem = () => {
    requestSidecar<DetectResponse>("detect_region", {}, isDetectResponse)
      .then((res) => {
        if (!res) return;
        setDetected(res);
        setRegion(res.region);
        setCity(res.suggested_city);
      })
      .catch(() => setDetected(null));
  };

  const status = detected?.status;
  const regionName = countryName(region);

  return (
    <div className="fixed inset-0 z-[110] flex items-center justify-center bg-black/50 p-4">
      <div
        role="dialog"
        aria-modal="true"
        className="w-full max-w-lg rounded-xl bg-[var(--bg)] p-6 shadow-xl"
      >
        <h2 className="text-lg font-semibold text-[var(--text-primary)]">
          {t("onboarding.regionTitle")}
        </h2>
        <p className="mt-2 text-sec text-[var(--text-secondary)]">
          {t("onboarding.regionBody")}
        </p>

        {mode === "onboarding"
        && (status === "match" || status === "timezone_only" || status === "conflict") ? (
          <p className="mt-5 text-sec text-[var(--text-primary)]">
            {t("onboarding.regionDetected", { country: regionName })}
          </p>
        ) : null}
        {mode === "onboarding" && status === "locale_only" ? (
          <p className="mt-5 text-sec text-[var(--text-primary)]">
            {t("onboarding.regionLessConfident", { country: regionName })}
          </p>
        ) : null}
        {mode === "onboarding" && status === "unknown" ? (
          <p className="mt-5 text-sec text-[var(--text-primary)]">
            {t("onboarding.regionCouldNotDetect")}
          </p>
        ) : null}

        {(mode === "settings" || showCountry
          || status === "unknown"
          || status === "conflict"
          || status === "timezone_only") ? (
          <label className="mt-5 block text-sec text-[var(--text-secondary)]">
            {t("onboarding.regionChangeCountry")}
            <select
              value={region}
              onChange={(event) => setRegion(event.target.value)}
              className="mt-2 h-9 w-full rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] px-3 text-body text-[var(--text-primary)]"
            >
              <option value="">---</option>
              {countryOptions.map((option) => (
                <option key={option.code} value={option.code}>
                  {option.name}
                </option>
              ))}
            </select>
          </label>
        ) : null}

        {mode === "onboarding" && status && status !== "unknown"
          && status !== "conflict" && status !== "timezone_only" ? (
          <Button
            variant="ghost"
            className="mt-3"
            onClick={() => setShowCountry(true)}
          >
            {t("onboarding.regionChangeCountry")}
          </Button>
        ) : null}

        <label className="mt-5 block text-sec text-[var(--text-secondary)]">
          {t("onboarding.regionCityLabel")}
          <input
            type="text"
            value={city}
            onChange={(event) => setCity(event.target.value)}
            placeholder={t("onboarding.regionCityPlaceholder")}
            className="mt-2 h-9 w-full rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] px-3 text-body text-[var(--text-primary)]"
          />
        </label>

        {mode === "settings" ? (
          <Button
            variant="ghost"
            className="mt-3"
            onClick={detectFromSystem}
          >
            {t("settings.regionDetect")}
          </Button>
        ) : null}

        <div className="mt-6 flex justify-end gap-2">
          {mode === "onboarding" ? (
            <>
              <Button variant="ghost" onClick={() => onSkip?.()}>
                {t("onboarding.regionSkip")}
              </Button>
              <Button
                variant="accent"
                disabled={!region || !city.trim()}
                onClick={() => onConfirm(region, city.trim())}
              >
                {t("onboarding.regionConfirm")}
              </Button>
            </>
          ) : (
            <>
              <Button variant="ghost" onClick={() => onCancel?.()}>
                {t("onboarding.regionCancel")}
              </Button>
              <Button
                variant="accent"
                disabled={!region || !city.trim()}
                onClick={() => onConfirm(region, city.trim())}
              >
                {t("onboarding.regionSave")}
              </Button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
