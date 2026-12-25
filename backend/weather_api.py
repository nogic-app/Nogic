"""Open-Meteo forecast lookups for clearly detected weather requests (ADR-125).

Requests are made only when the user asks for a forecast. Every answer carries
the CC BY 4.0 attribution required by Open-Meteo's data licence.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import httpx

from db import get_settings

Emit = Callable[[dict[str, Any]], None]

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
USER_AGENT = "Nogic/1.3 (contact@nogic.app)"
TIMEOUT_SECONDS = 12
EXTERNAL_APIS_SETTING = "enable_external_apis"
ATTRIBUTION = (
    "Weather data from Open-Meteo (CC BY 4.0)."
)
logger = logging.getLogger(__name__)

DISABLED_NOTICE = "Live weather lookup is unavailable because settings could not be read."
NO_MATCH = "No match on OpenStreetMap for that location. Try adding the city."
NO_INTERNET = "No internet connection. The forecast could not be fetched."
NO_DATA = "Open-Meteo returned no usable forecast for that location."

WEATHER_CODES = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "rime fog", 51: "light drizzle", 53: "moderate drizzle",
    55: "dense drizzle", 56: "light freezing drizzle",
    57: "dense freezing drizzle", 61: "slight rain", 63: "moderate rain",
    65: "heavy rain", 66: "light freezing rain", 67: "heavy freezing rain",
    71: "slight snow", 73: "moderate snow", 75: "heavy snow",
    77: "snow grains", 80: "slight rain showers", 81: "moderate rain showers",
    82: "violent rain showers", 85: "slight snow showers",
    86: "heavy snow showers", 95: "thunderstorm",
    96: "thunderstorm with hail", 99: "thunderstorm with heavy hail",
}


def _log(message: str) -> None:
    logger.info("[WEATHER] %s", message)


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _at(values: Any, index: int) -> Any:
    if isinstance(values, list) and index < len(values):
        return values[index]
    return None


def _code_label(code: Any) -> str:
    try:
        return WEATHER_CODES.get(int(code), "unknown conditions")
    except (TypeError, ValueError):
        return "unknown conditions"


def external_apis_enabled() -> bool:
    """The single gate for every outbound request this module can make."""
    try:
        return get_settings().get(EXTERNAL_APIS_SETTING, "false") == "true"
    except Exception:  # noqa: BLE001
        return False


def get_default_city() -> str:
    """Return the user's default city, honoring both new and legacy keys."""
    try:
        settings = get_settings()
    except Exception as error:  # noqa: BLE001 - keep failed reads diagnosable
        _log(f"could not read default location: {type(error).__name__}: {error}")
        return ""
    city = (settings.get("default_city") or "").strip()
    if city:
        return city
    value = settings.get("default_location") or ""
    return value.strip() if isinstance(value, str) else ""


def get_default_location() -> str:
    """DEPRECATED: use get_default_city() instead. Kept for backward compat."""
    return get_default_city()


def fetch_weather(
    lat: float, lon: float, forecast_day: int = 0
) -> dict[str, Any]:
    """Return structured conditions and hourly data for a forecast day.

    Never raises: a settings failure, an offline machine, or a malformed
    response all come back as a structured `error` the caller can report.
    """
    if not isinstance(forecast_day, int) or not 0 <= forecast_day <= 2:
        return {"error": "no_data"}
    if not external_apis_enabled():
        return {"error": "disabled"}
    try:
        response = httpx.get(
            FORECAST_URL,
            params={
                "latitude": round(lat, 5),
                "longitude": round(lon, 5),
                "current": (
                    "temperature_2m,relative_humidity_2m,apparent_temperature,"
                    "precipitation,weather_code,wind_speed_10m"
                ),
                "daily": (
                    "weather_code,temperature_2m_max,temperature_2m_min,"
                    "precipitation_sum,precipitation_probability_max"
                ),
                "hourly": (
                    "temperature_2m,weather_code,precipitation_probability"
                ),
                "forecast_days": 3,
                "timezone": "auto",
            },
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, OSError, ValueError):
        return {"error": "no_internet"}

    if not isinstance(payload, dict) or not isinstance(payload.get("current"), dict):
        return {"error": "no_data"}
    current = payload["current"]
    if _number(current.get("temperature_2m")) is None:
        return {"error": "no_data"}
    daily = payload.get("daily")
    daily = daily if isinstance(daily, dict) else {}
    hourly = payload.get("hourly")
    hourly = hourly if isinstance(hourly, dict) else {}
    current_time = current.get("time")
    times = hourly.get("time") if isinstance(hourly.get("time"), list) else []
    day_value = _at(daily.get("time"), forecast_day)
    if forecast_day:
        if not isinstance(day_value, str):
            return {"error": "no_data"}
        start_index = next(
            (
                index for index, value in enumerate(times)
                if isinstance(value, str) and value.startswith(day_value)
            ),
            None,
        )
        if start_index is None:
            return {"error": "no_data"}
    else:
        start_index = next(
            (
                index
                for index, value in enumerate(times)
                if isinstance(value, str)
                and (not isinstance(current_time, str) or value >= current_time)
            ),
            0,
        )
    hourly_rows: list[dict[str, Any]] = []
    for index in range(start_index, min(start_index + 24, len(times))):
        temperature = _number(_at(hourly.get("temperature_2m"), index))
        time_value = _at(times, index)
        if temperature is None or not isinstance(time_value, str):
            continue
        code = _at(hourly.get("weather_code"), index)
        probability = _number(
            _at(hourly.get("precipitation_probability"), index)
        )
        hourly_rows.append({
            "time": time_value,
            "temp": temperature,
            "condition": _code_label(code).title(),
            "icon_code": int(_number(code) or 0),
            "precipitation_probability": probability,
        })

    current_temperature = _number(current.get("temperature_2m"))
    assert current_temperature is not None
    temperature = current_temperature
    current_code = current.get("weather_code")
    current_feels_like = _number(current.get("apparent_temperature"))
    if forecast_day and len(hourly_rows) > 12:
        summary_hour = hourly_rows[12]
        temperature = summary_hour["temp"]
        current_code = summary_hour["icon_code"]
        current_feels_like = None
    high = _number(_at(daily.get("temperature_2m_max"), forecast_day))
    low = _number(_at(daily.get("temperature_2m_min"), forecast_day))
    rain_probability = _number(
        _at(daily.get("precipitation_probability_max"), forecast_day)
    )
    recommendation_temperature = high if forecast_day and high is not None else temperature
    if rain_probability is not None and rain_probability > 30:
        recommendation = "Bring an umbrella."
    elif recommendation_temperature < 10:
        recommendation = "Warm clothing recommended."
    elif recommendation_temperature > 28:
        recommendation = "Light clothing, stay hydrated."
    elif 15 <= recommendation_temperature <= 25 and (
        rain_probability is None or rain_probability <= 30
    ):
        recommendation = "Comfortable day for outdoor activities."
    else:
        recommendation = "Check conditions before heading out."

    today = {
        "high": high,
        "low": low,
        "rain_probability": rain_probability,
        "precipitation_sum": _number(
            _at(daily.get("precipitation_sum"), forecast_day)
        ),
    }
    _log(f"fetched forecast for {lat},{lon}")
    return {
        "latitude": payload.get("latitude"),
        "longitude": payload.get("longitude"),
        "timezone": str(payload.get("timezone") or ""),
        "date": str(day_value or ""),
        "forecast_day": forecast_day,
        "current": {
            "temp": temperature,
            "condition": _code_label(current_code).title(),
            "icon_code": int(_number(current_code) or 0),
            "feels_like": current_feels_like,
        },
        "today": today,
        "hourly": hourly_rows,
        "recommendation": recommendation,
        "attribution": ATTRIBUTION,
        "source_url": FORECAST_URL,
    }


def format_weather_answer(payload: dict[str, Any], label: str) -> str:
    """Render one citable, attributed weather block."""
    current = payload.get("current") or {}
    temperature = _number(current.get("temp"))
    feels = _number(current.get("feels_like"))
    today = payload.get("today") or {}
    if temperature is not None:
        reading = f"{round(temperature)} °C"
        if feels is not None:
            reading = f"{reading} (feels like {round(feels)} °C)"
    else:
        reading = "— °C"
    condition = str(current.get("condition") or "Unknown conditions")
    high = _number(today.get("high"))
    low = _number(today.get("low"))
    rain = _number(today.get("rain_probability"))
    lines = [
        f"Weather in {label}",
        f"{reading} · {condition}",
        (
            f"High {round(high)}°C · Low {round(low)}°C · "
            f"Rain probability {round(rain)}%"
            if high is not None and low is not None and rain is not None
            else "Today's forecast is available in the weather card."
        ),
        str(payload.get("recommendation") or ""),
        str(payload.get("attribution") or ATTRIBUTION),
    ]
    return "\n".join(lines)
