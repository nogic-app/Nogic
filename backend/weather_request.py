"""Recognising and answering clear natural-language forecast requests (ADR-125).

Detection is deliberately strict: only a clear weather ask with a named place
reaches the network, so ordinary chat — including questions that merely
mention weather — keeps its normal local answer. The actual HTTP call lives
in `weather_api`.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from site_search import search_location
from weather_api import (
    DISABLED_NOTICE,
    NO_DATA,
    NO_INTERNET,
    NO_MATCH,
    Emit,
    external_apis_enabled,
    fetch_weather,
    format_weather_answer,
    get_default_city as _get_default_city,
    get_default_location,
)
from weather_context import (
    _VERBS,
    extract_contextual_weather_location,
)
from weather_context import (
    clean_location as _clean_location,
)
from weather_context import (
    is_filler_only as _is_filler_only,
)
from weather_context import (
    plausible_location as _plausible_location,
)

_WEATHER_WORD = (
    r"(?:weather|temperature|temperatures|temp|forecast|rain(?:ing)?|"
    r"hot|cold|warm|cool|météo|meteo|pronostico|previs(?:ã|a)o|"
    r"chaud|chaude|froid|froide|(?:ال)?طقس)"
)
_TOMORROW_WORD = re.compile(
    r"\b(?:tomorrow|demain|mañana|manana|amanhã|amanha|غدا|غداً)\b",
    re.IGNORECASE,
)
_TAIL = r"[^?]*)[.?!]?\s*$"
_ASK_PREFIX = re.compile(
    rf"^(?:(?:what(?:'s|’s| is)|how(?:'s|’s| is)|will|is it|are|should|"
    rf"can|could|do|does|would|might|any|quelle|quel|comment|est-ce|"
    rf"ما|كيف|هل|quelle est|quel est|quelle sera|"
    rf"cómo está|como está|qual é)\b[^?]*?\b{_WEATHER_WORD}\b)",
    re.IGNORECASE,
)
_WEATHER_FIRST = re.compile(
    rf"^{_WEATHER_WORD}\b\s*(?:(?:in|at|for|à|de|pour|para|en|في)\s+)?"
    rf"(?P<loc>{_TAIL}",
    re.IGNORECASE,
)
_LOC_THEN_WEATHER = re.compile(
    rf"^(?P<loc>[^?]{{2,60}}?)\s+{_WEATHER_WORD}\b(?P<rest>{_TAIL}",
    re.IGNORECASE,
)
_PREPOSITION = re.compile(
    rf"\b(?:in|at|for|near|around|à|de|pour|para|en|في)\s+"
    rf"(?P<loc>{_TAIL}",
    re.IGNORECASE,
)
DEFAULT_LOCATION_NOTICE = (
    "Set a default location in Settings → General, or include a city in "
    "your weather question."
)
logger = logging.getLogger(__name__)


get_default_location = _get_default_city


def get_default_city() -> str:
    """Return the configured default city while preserving legacy test patching."""
    return get_default_location()


def _log(message: str) -> None:
    logger.info("[WEATHER] %s", message)


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _extract_explicit_weather_location(question: str) -> str | None:
    """Return a named or default location for an explicit weather ask."""
    text = (question or "").strip()
    if not text or not re.search(rf"\b{_WEATHER_WORD}\b", text, re.IGNORECASE):
        return None

    words = {
        word.strip("’'").casefold()
        for word in re.findall(r"[\w'’]+", text.casefold())
    }
    if words.intersection(_VERBS):
        return None

    ask = _ASK_PREFIX.match(text)
    first = _WEATHER_FIRST.match(text)
    tail = _LOC_THEN_WEATHER.match(text)
    if not (ask or first or tail):
        return None

    candidate: str | None = None
    if ask:
        found = _PREPOSITION.search(text)
        candidate = found.group("loc") if found else None
    else:
        if first:
            candidate = first.group("loc")
        elif tail and _is_filler_only(tail.group("rest")):
            candidate = tail.group("loc")
        elif tail:
            found = _PREPOSITION.search(tail.group("rest"))
            lead = tail.group("rest")[: found.start()] if found else ""
            if found and not any(word in _VERBS for word in lead.split()):
                candidate = found.group("loc")
        else:
            found = _PREPOSITION.search(text)
            candidate = found.group("loc") if found else None

    cleaned = _clean_location(candidate)
    if cleaned and _plausible_location(cleaned):
        return cleaned

    default_location = get_default_city()
    if default_location:
        _log(f"No city detected, using default: {default_location}")
        return default_location
    return ""


def extract_weather_location(
    question: str, history: list[dict[str, Any]] | None = None
) -> str | None:
    """Return a location for an explicit weather ask or short follow-up."""
    location = _extract_explicit_weather_location(question)
    if location is not None or not history:
        return location
    return extract_contextual_weather_location(
        question, history, _extract_explicit_weather_location
    )


def _answer(
    text: str,
    emit: Emit,
    req_id: Any,
    weather_data: dict[str, Any] | None = None,
    weather_location: str | None = None,
) -> dict[str, Any]:
    emit({"type": "chat_chunk", "id": req_id, "content": text})
    result: dict[str, Any] = {
        "answer": text,
        "sources": [],
        "plant_data": [],
        "site_data": None,
        "intent": "weather",
        "web_used": False,
        "thinking": "",
    }
    if weather_data is not None and weather_location:
        result["weather_data"] = weather_data
        result["weather_location"] = weather_location
    return result


def _parse_coordinates(location: str) -> tuple[float, float] | None:
    parts = [part.strip() for part in location.split(",")]
    if len(parts) != 2:
        return None
    lat, lon = _number(parts[0]), _number(parts[1])
    if lat is None or lon is None:
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def _respond(
    location: str, emit: Emit, req_id: Any, forecast_day: int = 0
) -> dict[str, Any]:
    """Resolve, fetch, and answer — the only place an HTTP call is made."""
    if not external_apis_enabled():
        _log("blocked: External APIs setting is off")
        return _answer(DISABLED_NOTICE, emit, req_id)
    coordinates = _parse_coordinates(location)
    if coordinates is None:
        emit({
            "type": "chat_step",
            "id": req_id,
            "step": "searching OpenStreetMap · reading Open-Meteo",
        })
        found = search_location(location)
        if found.get("error") == "no_internet":
            return _answer(NO_INTERNET, emit, req_id)
        if found.get("error"):
            return _answer(NO_MATCH, emit, req_id)
        coordinates = (float(found["lat"]), float(found["lon"]))
    else:
        emit({
            "type": "chat_step",
            "id": req_id,
            "step": "reading Open-Meteo",
        })

    payload = fetch_weather(*coordinates, forecast_day=forecast_day)
    error = payload.get("error")
    if error == "disabled":
        return _answer(DISABLED_NOTICE, emit, req_id)
    if error == "no_internet":
        return _answer(NO_INTERNET, emit, req_id)
    if error:
        return _answer(NO_DATA, emit, req_id)
    return _answer(
        format_weather_answer(
            payload,
            f"{location} tomorrow" if forecast_day == 1 else location,
        ),
        emit,
        req_id,
        weather_data=payload,
        weather_location=location,
    )


def maybe_weather_answer(
    question: str,
    emit: Emit,
    req_id: Any,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Answer explicit weather questions and relevant conversational follow-ups.

    Returns None for everything else so ordinary chat is never hijacked.
    """
    location = extract_weather_location(question)
    contextual = location is None
    if contextual:
        location = extract_weather_location(question, history)
    if location is None:
        return None
    if not location:
        return _answer(DEFAULT_LOCATION_NOTICE, emit, req_id)
    request_type = "contextual follow-up" if contextual else "explicit request"
    _log(f"{request_type}: {question.strip()[:60]} → {location}")
    forecast_day = 1 if _TOMORROW_WORD.search(question) else 0
    return _respond(location, emit, req_id, forecast_day)
