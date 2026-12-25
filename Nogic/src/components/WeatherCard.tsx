import {
  Cloud,
  CloudFog,
  CloudLightning,
  CloudRain,
  CloudSnow,
  CloudSun,
  Moon,
  Sun,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import type { WeatherData } from "@/weather.ts";

const WEATHER_CONDITION_KEYS: Record<number, string> = {
  0: "clearSky",
  1: "mainlyClear",
  2: "partlyCloudy",
  3: "overcast",
  45: "fog",
  48: "rimeFog",
  51: "lightDrizzle",
  53: "moderateDrizzle",
  55: "denseDrizzle",
  56: "lightFreezingDrizzle",
  57: "denseFreezingDrizzle",
  61: "slightRain",
  63: "moderateRain",
  65: "heavyRain",
  66: "lightFreezingRain",
  67: "heavyFreezingRain",
  71: "slightSnow",
  73: "moderateSnow",
  75: "heavySnow",
  77: "snowGrains",
  80: "slightRainShowers",
  81: "moderateRainShowers",
  82: "violentRainShowers",
  85: "slightSnowShowers",
  86: "heavySnowShowers",
  95: "thunderstorm",
  96: "thunderstormWithHail",
  99: "thunderstormWithHeavyHail",
};

const WEATHER_RECOMMENDATION_KEYS: Record<string, string> = {
  "Bring an umbrella.": "umbrella",
  "Warm clothing recommended.": "warmClothing",
  "Light clothing, stay hydrated.": "lightClothing",
  "Comfortable day for outdoor activities.": "comfortable",
  "Check conditions before heading out.": "checkConditions",
};

interface WeatherCardProps {
  data: WeatherData;
  location: string;
}

function WeatherIcon({
  code,
  className,
}: {
  code: number;
  className: string;
}) {
  if (code === 0) return <Sun className={className} aria-hidden="true" />;
  if (code === 1 || code === 2) {
    return <CloudSun className={className} aria-hidden="true" />;
  }
  if (code === 45 || code === 48) {
    return <CloudFog className={className} aria-hidden="true" />;
  }
  if (code >= 51 && code <= 67) {
    return <CloudRain className={className} aria-hidden="true" />;
  }
  if (code >= 71 && code <= 86) {
    return <CloudSnow className={className} aria-hidden="true" />;
  }
  if (code >= 95) {
    return <CloudLightning className={className} aria-hidden="true" />;
  }
  return <Cloud className={className} aria-hidden="true" />;
}

function dateValue(value: string | undefined): Date {
  if (value && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const [year, month, day] = value.split("-").map(Number);
    return new Date(year, month - 1, day, 12);
  }
  return new Date();
}

function formatTime(value: string): string {
  return value.split("T")[1]?.slice(0, 5) ?? value;
}

function temperature(value: number | null): string {
  return value === null ? "—" : `${Math.round(value)}°C`;
}

function recommendationIcon(data: WeatherData): string {
  if ((data.today.rain_probability ?? 0) > 30) return "🌧️";
  if (data.current.temp < 10 || data.current.temp > 28) return "🌡️";
  return "☀️";
}

function weatherCondition(code: number, t: (key: string) => string): string {
  const key = WEATHER_CONDITION_KEYS[code] ?? "unknownConditions";
  return t(`weatherConditions.${key}`);
}

function weatherRecommendation(
  recommendation: string,
  t: (key: string) => string,
): string {
  const key = WEATHER_RECOMMENDATION_KEYS[recommendation];
  return key
    ? t(`settings.weatherRecommendations.${key}`)
    : recommendation;
}

export function WeatherCard({ data, location }: WeatherCardProps) {
  const { t, i18n } = useTranslation();
  const displayLocation = location.trim() || "Unknown Location";
  const formattedDate = new Intl.DateTimeFormat(i18n.language, {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric",
  }).format(dateValue(data.date));
  const hourly = data.hourly.slice(0, 12);
  const isTomorrow = data.forecast_day === 1;
  const highLabel = isTomorrow
    ? t("settings.forecastHigh")
    : t("settings.todayHigh");
  const lowLabel = isTomorrow
    ? t("settings.forecastLow")
    : t("settings.tonightLow");

  return (
    <section className="mt-4 w-full space-y-4">
      <h3 className="text-sm text-[var(--text-secondary)]">
        {t(
          isTomorrow ? "settings.weatherTomorrowHeader" : "settings.weatherHeader",
          { location: displayLocation, date: formattedDate },
        )}
      </h3>

      <div className="flex items-center justify-between gap-4 rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] p-4">
        <div>
          <div className="text-4xl font-semibold text-[var(--text-primary)]">
            {temperature(data.current.temp)}
          </div>
          <p className="mt-1 text-sm text-[var(--text-primary)]">
            {weatherCondition(data.current.icon_code, t)}
          </p>
          {data.current.feels_like !== null && (
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              {t("settings.feelsLike", {
                temp: temperature(data.current.feels_like),
              })}
            </p>
          )}
        </div>
        <WeatherIcon
          code={data.current.icon_code}
          className="h-12 w-12 shrink-0 text-[var(--accent)]"
        />
      </div>

      <div className="grid grid-cols-3 divide-x divide-[var(--border)] rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)]">
        <div className="flex flex-col items-center gap-1 p-3 text-center">
          <Sun className="h-5 w-5 text-[var(--accent)]" aria-hidden="true" />
          <span className="text-sm font-semibold text-[var(--text-primary)]">
            {temperature(data.today.high)}
          </span>
          <span className="text-xs text-[var(--text-secondary)]">
            {highLabel}
          </span>
        </div>
        <div className="flex flex-col items-center gap-1 p-3 text-center">
          <Moon className="h-5 w-5 text-[var(--accent)]" aria-hidden="true" />
          <span className="text-sm font-semibold text-[var(--text-primary)]">
            {temperature(data.today.low)}
          </span>
          <span className="text-xs text-[var(--text-secondary)]">
            {lowLabel}
          </span>
        </div>
        <div className="flex flex-col items-center gap-1 p-3 text-center">
          <CloudRain
            className="h-5 w-5 text-[var(--accent)]"
            aria-hidden="true"
          />
          <span className="text-sm font-semibold text-[var(--text-primary)]">
            {data.today.rain_probability === null
              ? "—"
              : `${Math.round(data.today.rain_probability)}%`}
          </span>
          <span className="text-xs text-[var(--text-secondary)]">
            {t("settings.rainProbability")}
          </span>
        </div>
      </div>

      <div>
        <h4 className="mb-2 text-sm font-semibold text-[var(--text-primary)]">
          {t("settings.hourlyForecast")}
        </h4>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--border)] text-xs text-[var(--text-secondary)]">
                <th className="px-2 py-2 font-medium">{t("settings.time")}</th>
                <th className="px-2 py-2 font-medium">
                  {t("settings.condition")}
                </th>
                <th className="px-2 py-2 text-right font-medium">
                  {t("settings.temperature")}
                </th>
              </tr>
            </thead>
            <tbody>
              {hourly.map((hour) => (
                <tr
                  key={hour.time}
                  className="border-b border-[var(--border)] text-[var(--text-primary)] last:border-b-0"
                >
                  <td className="px-2 py-2 tabular-nums">
                    {formatTime(hour.time)}
                  </td>
                  <td className="px-2 py-2">
                    {weatherCondition(hour.icon_code, t)}
                  </td>
                  <td className="px-2 py-2 text-right tabular-nums">
                    {temperature(hour.temp)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <p className="rounded-lg bg-[var(--accent-subtle)] p-3 text-sm text-[var(--text-primary)]">
        <span className="font-medium">{t("settings.recommendation")} </span>
        {weatherRecommendation(data.recommendation, t)}{" "}
        {recommendationIcon(data)}
      </p>
      <p className="text-xs text-[var(--text-tertiary)]">
        {t("settings.weatherAttribution")}
      </p>
    </section>
  );
}
