"""Parse and normalize structured content returned by PPTX models."""

from __future__ import annotations

import html
import json
import re
import sys
from typing import Any

_ITEM_KEY = re.compile(r"(card|step|stat|plant)s?\d+$", re.IGNORECASE)


_ITEM_TARGETS = {
    "card": "cards",
    "step": "steps",
    "stat": "stats",
    "plant": "plants",
}


_TITLE_LEAD = re.compile(
    r"^\s*(?:cr[ée]ez|cr[ée]er|g[ée]n[ée]rez|g[ée]n[ée]rer|faites|faire|"
    r"create|generate|make|build)\b[^.?!]{0,80}?\b"
    r"(?:pr[ée]sentation|presentation|deck|slides?|diapositives?)\b",
    re.IGNORECASE,
)


_TITLE_TOPIC = re.compile(
    _TITLE_LEAD.pattern + r"[^.?!]{0,40}?\b(?:sur|about|on|for)\b\s*",
    re.IGNORECASE,
)


_TITLE_OF = re.compile(
    _TITLE_LEAD.pattern + r"\s*(?:de|d'|of)\s*", re.IGNORECASE
)


def clean_html(text: str) -> str:
    """Decode entities, convert line-break tags, and strip remaining HTML tags."""
    if not isinstance(text, str):
        return text
    text = html.unescape(text)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def normalize_plant(plant: dict[str, Any]) -> dict[str, Any]:
    """Normalize one plant-card record into separate renderer fields."""
    if not isinstance(plant, dict):
        return plant
    for key in ("latin_name", "water_need", "sun_exposure", "mature_height",
                "common_name", "native_to", "notes", "source"):
        if key in plant and isinstance(plant[key], str):
            plant[key] = clean_html(plant[key])
    latin = str(plant.get("latin_name") or "")
    if "(" in latin:
        base, suffix = latin.split("(", 1)
        plant["latin_name"] = base.strip()
        plant["common_name"] = suffix.rstrip(")").strip()
    return plant


def _clean_strings(value: Any) -> Any:
    if isinstance(value, str):
        return clean_html(value)
    if isinstance(value, list):
        return [_clean_strings(item) for item in value]
    if isinstance(value, dict):
        return {key: _clean_strings(item) for key, item in value.items()}
    return value


def _title_from_query(query: str) -> str:
    """Turn a deck request into a readable title, without inventing content."""
    title = query.strip()
    for pattern in (_TITLE_TOPIC, _TITLE_OF):
        candidate = pattern.sub("", title).strip()
        if candidate != title:
            title = candidate
            break
    if not title:
        title = query.strip()
    title = title[0].upper() + title[1:] if title else "Presentation"
    if len(title) > 80:
        title = title[:80].rsplit(" ", 1)[0].rstrip(",;:.") or title[:80]
    return title


def _normalize_deck(content: dict[str, Any], query: str) -> None:
    """Flatten model-specific slide shapes into the renderer's flat contract.

    Small models sometimes nest every field under a "content" object, echo the
    template's "slots" back, or emit repeated items as card1..card4 /
    step1..step3 instead of the "cards" and "steps" lists the renderer reads.
    Left as-is, those slides render with no text at all — the user sees a
    blank page, not a calm adaptation.
    """
    slides = content.get("slides")
    if not isinstance(slides, list):
        return
    for slide in slides:
        if not isinstance(slide, dict):
            continue
        for key in list(slide):
            slide[key] = _clean_strings(slide[key])
        plants = slide.get("plants")
        if isinstance(plants, list):
            slide["plants"] = [
                normalize_plant(plant) if isinstance(plant, dict) else plant
                for plant in plants
            ]
        nested = slide.pop("content", None)
        if isinstance(nested, dict):
            for key, value in nested.items():
                if slide.get(key) in (None, "", []):
                    slide[key] = value
        slide.pop("slots", None)
        groups: dict[str, list[dict[str, Any]]] = {}
        for key in list(slide):
            match = _ITEM_KEY.fullmatch(key)
            if not match:
                continue
            value = slide.pop(key)
            if isinstance(value, dict):
                groups.setdefault(_ITEM_TARGETS[match.group(1).lower()], []).append(value)
        for field, items in groups.items():
            if isinstance(slide.get(field), list) or not 2 <= len(items) <= 8:
                continue
            slide[field] = items
            print(
                f"[PPTX] Collected {len(items)} nested {field} into a list.",
                file=sys.stderr,
            )
    first = slides[0] if slides else None
    if (
        isinstance(first, dict)
        and first.get("block") == "title"
        and not str(first.get("heading") or "").strip()
    ):
        first["heading"] = _title_from_query(query)
        print(
            "[PPTX] Title slide had no heading; using the request text.",
            file=sys.stderr,
        )


def _content_from_response(response: Any) -> dict[str, Any]:
    message = (
        response.get("message")
        if hasattr(response, "get")
        else getattr(response, "message", None)
    )
    raw = (
        message.get("content")
        if hasattr(message, "get")
        else getattr(message, "content", None)
    )
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("The PPTX content model returned an empty response.")
    if hasattr(response, "get") and response.get("done_reason") == "length":
        raise ValueError(
            "The PPTX content model output was truncated mid-response "
            "(hit its token limit); retry with a shorter request."
        )
    candidate = raw.strip()
    if candidate.startswith("```"):
        candidate = candidate.removeprefix("```json").removeprefix("```")
        candidate = candidate.removesuffix("```").strip()
    if not candidate.startswith("{"):
        start, end = candidate.find("{"), candidate.rfind("}")
        if start < 0 or end < start:
            raise ValueError("The PPTX content model did not return a JSON object.")
        candidate = candidate[start : end + 1]
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as error:
        # Small models emit trailing commas and single quotes even with
        # format="json". Repair once; a bare comma before } or ] is never
        # valid JSON, and unquoted 'key' pairs are a common model quirk.
        repaired = re.sub(r",(\s*[}\]])", r"\1", candidate)
        repaired = re.sub(
            r"(?<=[:,\[{]\s)'([^'\n]*)'(?=\s*[:,\]}])", r'"\1"', repaired
        )
        try:
            parsed = json.loads(repaired)
        except json.JSONDecodeError as retry_error:
            start = max(0, retry_error.pos - 120)
            snippet = repaired[start : retry_error.pos + 120].replace("\n", "\\n")
            raise ValueError(
                f"Content JSON invalid at char {retry_error.pos} "
                f"({retry_error.msg}); near: {snippet!r}"
            ) from error
    if not isinstance(parsed, dict):
        raise TypeError("Generated PPTX content must be a JSON object.")
    return parsed
