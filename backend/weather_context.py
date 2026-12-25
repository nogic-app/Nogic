"""Short conversational follow-ups for natural-language weather requests."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

_FILLER = frozenset({
    "today", "tonight", "tomorrow", "yesterday", "now", "right", "this",
    "next", "week", "weekend", "weekdays", "day", "days", "morning",
    "afternoon", "evening", "night", "cette", "ce", "cet", "semaine",
    "demain", "hier", "aujourd", "hui", "matin", "midi", "soir", "nuit",
    "hoy", "manana", "mañana", "amanha", "amanhã", "hoje", "agora",
    "semana", "noche", "in", "at", "for", "à", "a", "de", "en", "pour",
    "para", "o", "la", "le", "les", "el", "los", "las", "um", "uma", "في",
    "the", "and", "or", "there", "here", "like", "hot", "cold", "warm",
    "cool", "rainy", "sunny", "windy", "cloudy", "humid", "dry", "wet",
    "weather", "forecast", "temperature", "temperatures", "temp", "météo",
    "meteo", "rain", "raining", "nice", "good", "bad", "going", "be", "is",
    "are", "was", "were", "expected", "my", "your", "our", "their",
    "outside", "outdoors", "outdoor", "اليوم", "غدا", "غداً", "الآن", "it",
    "that", "then", "later", "monday", "tuesday", "wednesday", "thursday",
    "friday", "saturday", "sunday",
})
_QUESTION_WORDS = frozenset({
    "how", "what", "when", "which", "why", "who", "whose", "does", "do",
    "did", "is", "are", "was", "were", "can", "could", "should", "would",
    "will", "shall", "may", "might", "if", "whether", "i", "we", "you",
    "they", "my", "our", "your", "their", "this", "that", "tell", "give",
    "show", "quel", "quelle", "quels", "quelles", "comment", "pourquoi",
    "combien", "cómo", "como", "que", "qual", "quanto", "meu", "minha",
})
_VERBS = frozenset({
    "affect", "affects", "affected", "affectent", "impact", "impacts",
    "impacta", "impacte", "influence", "influences", "change", "changes",
    "changent", "cause", "causes", "help", "helps", "aident", "aide",
    "determine", "determines", "shape", "shapes", "kill", "kills", "grow",
    "grows", "survive", "survives", "thrive", "thrives", "need", "needs",
    "prefer", "prefers", "mean", "means", "mata", "crece", "ayuda",
    "prejudica", "matam", "crescem",
})


def clean_location(raw: str | None) -> str:
    words = [
        word for word in re.split(r"\s+", (raw or "").strip().strip("?.!,;:"))
        if word and word.casefold() not in _FILLER
    ]
    return " ".join(words).strip(" ,")[:80]


def is_filler_only(rest: str) -> bool:
    words = re.findall(r"[\w'’]+", (rest or "").casefold())
    return all(word in _FILLER for word in words)


def plausible_location(cleaned: str) -> bool:
    words = [word.strip("’'").casefold() for word in cleaned.split()]
    words = [word for word in words if word]
    return not words or (
        words[0] not in _QUESTION_WORDS
        and not any(word in _VERBS for word in words)
    )


def extract_contextual_weather_location(
    query: str,
    history: list[dict[str, Any]],
    explicit_location: Callable[[str], str | None],
) -> str | None:
    """Resolve a short city or time follow-up against the latest weather turn."""
    text = query.strip()
    if not text or len(re.findall(r"\b\w+\b", text)) >= 10:
        return None
    recent = [message for message in history if isinstance(message, dict)]
    if (
        recent
        and recent[-1].get("role") == "user"
        and isinstance(recent[-1].get("content"), str)
        and recent[-1]["content"].strip() == text
    ):
        recent.pop()
    recent = recent[-3:]
    previous_user = next(
        (message for message in reversed(recent) if message.get("role") == "user"),
        None,
    )
    previous_assistant = next(
        (message for message in reversed(recent)
         if message.get("role") == "assistant"),
        None,
    )
    previous_location = None
    if previous_assistant and isinstance(previous_assistant.get("weather_data"), dict):
        stored_location = previous_assistant.get("weather_location")
        if isinstance(stored_location, str) and stored_location.strip():
            previous_location = stored_location.strip()
    if previous_location is None and previous_user:
        content = previous_user.get("content")
        if isinstance(content, str):
            previous_location = explicit_location(content)
    if previous_location is None:
        return None

    follow_up = re.match(
        r"^(?:(?:what|how)\s+about|and)\s+(?:in\s+)?(.+?)\s*[?.!]*$",
        text,
        re.IGNORECASE,
    )
    if not follow_up:
        return None
    candidate_text = follow_up.group(1)
    candidate = clean_location(candidate_text)
    if candidate and plausible_location(candidate):
        return candidate
    if not candidate or is_filler_only(candidate_text):
        return previous_location
    return None
