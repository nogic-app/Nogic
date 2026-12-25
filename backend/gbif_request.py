"""Recognising and answering explicit plant-range requests (ADR-126).

Detection is deliberately strict: only a question that is *about* a plant's
native range or global distribution reaches the network, so ordinary plant
and law chat keeps its normal local answer. The HTTP calls live in
`gbif_api`.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable
from typing import Any

from gbif_api import (
    DISABLED_NOTICE,
    NO_DATA,
    NO_INTERNET,
    NO_MATCH,
    USAGE_HINT,
    fetch_plant_species_detailed,
    format_gbif_answer,
)
from weather_api import external_apis_enabled

Emit = Callable[[dict[str, Any]], None]

# Words that may surround, but never constitute, a species name.
_STOP_WORDS = frozenset({
    "the", "a", "an", "this", "that", "these", "those", "my", "our", "your",
    "their", "some", "all", "any", "how", "what", "when", "which", "why",
    "who", "whose", "does", "did", "have", "has", "is", "are", "was", "were",
    "can", "could", "should", "would", "will", "may", "might", "if",
    "whether", "tell", "give", "show", "explain", "describe", "of", "in",
    "for", "to", "at", "by", "with", "and", "or", "not", "but", "about",
    "affect", "affects", "impact", "impacts", "influence", "change",
    "changes", "help", "helps", "need", "needs", "prefer", "prefers",
    "grows", "grow", "survive", "thrives", "plant", "plants",
    "tree", "trees", "species", "soil", "water", "design", "garden",
    "site", "landscape", "park", "city", "region", "country",
})

_NAME = r"([A-Za-zÀ-ÿ][\w.\-']*(?:[ \-][A-Za-zÀ-ÿ][\w.\-']*){0,3})"
_PATTERNS = (
    re.compile(rf"\bnative range of\s+{_NAME}", re.IGNORECASE),
    re.compile(rf"\b(?:global|natural|worldwide|known)?\s*distribution of\s+{_NAME}", re.IGNORECASE),
    re.compile(rf"\borigin of\s+{_NAME}", re.IGNORECASE),
    re.compile(rf"\bwhere\s+(?:does|do)\s+{_NAME}\s+(?:grow|occur|thrive|come|live)\b", re.IGNORECASE),
    re.compile(rf"\b(?:is|are)\s+{_NAME}\s+native\b", re.IGNORECASE),
    re.compile(rf"\b{_NAME}\s+(?:native range|global distribution|natural distribution)\b", re.IGNORECASE),
    re.compile(rf"\baire de répartition de\s+{_NAME}", re.IGNORECASE),
    re.compile(rf"\brépartition\s+de\s+{_NAME}", re.IGNORECASE),
    re.compile(rf"\bdistribuci[óo]n de\s+{_NAME}", re.IGNORECASE),
    re.compile(rf"\bdistribui[çc][ãa]o de\s+{_NAME}", re.IGNORECASE),
    re.compile(rf"\bo[ùu]\s+pousse\s+{_NAME}", re.IGNORECASE),
)


def _log(message: str) -> None:
    print(f"[GBIF] {message}", file=sys.stderr, flush=True)


def _plausible_species(name: str) -> bool:
    """Reject sentence-shaped tails so conceptual chat keeps normal answers."""
    words = [word.strip("’'").casefold() for word in name.split() if word.strip("’'")]
    if not words or len(name) > 60:
        return False
    return not any(word in _STOP_WORDS for word in words)


def extract_gbif_species(question: str) -> str | None:
    """Return the plant a range question is about, else None.

    Returns None for everything that is not an explicit native-range or
    global-distribution ask, so ordinary chat is never hijacked.
    """
    text = (question or "").strip()
    if not text or len(text) > 400:
        return None
    for pattern in _PATTERNS:
        found = pattern.search(text)
        if not found:
            continue
        name = " ".join(found.group(1).split()).strip(" .?,;:!\"'’")
        if _plausible_species(name):
            return name
    return None


def _answer(text: str, emit: Emit, req_id: Any) -> dict[str, Any]:
    emit({"type": "chat_chunk", "id": req_id, "content": text})
    return {
        "answer": text,
        "sources": [],
        "plant_data": [],
        "site_data": None,
        "intent": "gbif",
        "web_used": False,
        "thinking": "",
    }


def _respond(name: str, emit: Emit, req_id: Any, strict: bool) -> dict[str, Any] | None:
    """Resolve, fetch, and answer — the only place a GBIF call is made.

    `strict=False` (natural-language detection) returns None when GBIF has
    no match, so the question falls through to normal chat.
    """
    if not external_apis_enabled():
        _log("blocked: External APIs setting is off")
        return _answer(DISABLED_NOTICE, emit, req_id)
    emit({
        "type": "chat_step",
        "id": req_id,
        "step": "searching GBIF · reading occurrences",
    })
    records, error = fetch_plant_species_detailed(name)
    if error == "disabled":
        return _answer(DISABLED_NOTICE, emit, req_id)
    if error == "no_internet":
        return _answer(NO_INTERNET, emit, req_id)
    if error == "no_match":
        if not strict:
            return None
        return _answer(NO_MATCH, emit, req_id)
    if error or not records:
        return _answer(NO_DATA, emit, req_id)
    return _answer(format_gbif_answer(records), emit, req_id)


def run_gbif_command(argument: str, emit: Emit, req_id: Any) -> dict[str, Any]:
    """Handle the explicit `/gbif <plant name>` slash command."""
    name = " ".join((argument or "").split()).strip(" .?,;:!\"'‘’“”")
    if not name:
        return _answer(USAGE_HINT, emit, req_id)
    return _respond(name, emit, req_id, strict=True)


def maybe_gbif_answer(
    question: str, emit: Emit, req_id: Any
) -> dict[str, Any] | None:
    """Answer only an explicit native-range / distribution question."""
    name = extract_gbif_species(question)
    if name is None:
        return None
    _log(f"explicit plant-range request: {question.strip()[:60]}")
    return _respond(name, emit, req_id, strict=False)
