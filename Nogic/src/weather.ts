export interface WeatherCurrent {
  temp: number;
  condition: string;
  icon_code: number;
  feels_like: number | null;
}

export interface WeatherToday {
  high: number | null;
  low: number | null;
  rain_probability: number | null;
  precipitation_sum: number | null;
}

export interface WeatherHour {
  time: string;
  temp: number;
  condition: string;
  icon_code: number;
  precipitation_probability: number | null;
}

export interface WeatherData {
  current: WeatherCurrent;
  today: WeatherToday;
  hourly: WeatherHour[];
  recommendation: string;
  attribution: string;
  date?: string;
  timezone?: string;
  forecast_day?: 0 | 1 | 2;
}

function isNumberOrNull(value: unknown): value is number | null {
  return value === null || (typeof value === "number" && Number.isFinite(value));
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isWeatherHour(value: unknown): value is WeatherHour {
  return (
    isRecord(value) &&
    typeof value.time === "string" &&
    typeof value.temp === "number" &&
    Number.isFinite(value.temp) &&
    typeof value.condition === "string" &&
    typeof value.icon_code === "number" &&
    Number.isFinite(value.icon_code) &&
    isNumberOrNull(value.precipitation_probability)
  );
}

export function isWeatherData(value: unknown): value is WeatherData {
  if (
    !isRecord(value) ||
    !isRecord(value.current) ||
    !isRecord(value.today) ||
    !Array.isArray(value.hourly)
  ) {
    return false;
  }
  const { current, today } = value;
  return (
    typeof current.temp === "number" &&
    Number.isFinite(current.temp) &&
    typeof current.condition === "string" &&
    typeof current.icon_code === "number" &&
    Number.isFinite(current.icon_code) &&
    isNumberOrNull(current.feels_like) &&
    isNumberOrNull(today.high) &&
    isNumberOrNull(today.low) &&
    isNumberOrNull(today.rain_probability) &&
    isNumberOrNull(today.precipitation_sum) &&
    value.hourly.every(isWeatherHour) &&
    typeof value.recommendation === "string" &&
    typeof value.attribution === "string" &&
    (value.date === undefined || typeof value.date === "string") &&
    (value.timezone === undefined || typeof value.timezone === "string") &&
    (value.forecast_day === undefined ||
      value.forecast_day === 0 ||
      value.forecast_day === 1 ||
      value.forecast_day === 2)
  );
}
