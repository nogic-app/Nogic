"""Validate and generate chart data grounded in retrieved presentation context."""

from __future__ import annotations

import math
import re
import sys
import time
from typing import Any

import ollama

from chat_engine import resolve_architect_model
from pptx_content_parser import _content_from_response
from pptx_plants import plant_csv_rows as _plant_csv_rows


def _log(message: str) -> None:
    print(f"[PPTX] {message}", file=sys.stderr)


CHART_SPEC_TYPES = {"bar", "line", "pie", "scatter", "area"}


_CHART_BLOCK_PREFERENCE = (
    "chart_left_bullets_right",
    "chart_right_bullets_left",
    "full_width_chart",
)


_NUMBER_TOKEN = re.compile(r"\d+(?:[.,]\d+)?")


def _is_french_query(query: str) -> bool:
    """Cheap heuristic for choosing a French chart metric label."""
    tokens = set(re.findall(r"[a-zà-ÿ]+", query.casefold()))
    markers = {
        "le", "la", "les", "un", "une", "des", "du", "de", "pour", "avec",
        "sur", "dans", "et", "en", "au", "aux", "par", "plantes", "plante",
        "jardin", "presentation", "diapositives", "secheresse",
    }
    return len(tokens & markers) >= 2


def _deck_plant_chart_spec(
    content: dict[str, Any], query: str
) -> dict[str, Any] | None:
    """Build a mature-height chart from the plants already on the deck.

    The French/English query may not contain a species name the plant table
    can match, while the plant-card slide carries verified Latin names. This
    uses those names to plot real CSV heights, so the chart stays grounded
    even when query-based retrieval comes back empty.
    """
    slides = content.get("slides")
    if not isinstance(slides, list):
        return None
    csv_rows = _plant_csv_rows()
    labels: list[str] = []
    values: list[float] = []
    for slide in slides:
        if not isinstance(slide, dict):
            continue
        plants = slide.get("plants")
        if not isinstance(plants, list):
            continue
        for plant in plants:
            if not isinstance(plant, dict):
                continue
            latin = str(plant.get("latin_name") or "").strip()
            height = (
                (csv_rows.get(latin.casefold()) or {}).get("height_m") or ""
            ).strip()
            if not latin or not height:
                continue
            try:
                value = float(height.replace(",", "."))
            except ValueError:
                continue
            if latin in labels:
                continue
            labels.append(latin)
            values.append(value)
    if len(labels) < 2:
        return None
    return {
        "type": "bar",
        "title": "Hauteur à maturité (m)" if _is_french_query(query) else "Mature height (m)",
        "unit": "m",
        "data": {"labels": labels, "values": values},
    }


def _valid_chart_spec(spec: Any) -> bool:
    """Return whether a chart_spec is renderable and meaningful.

    Requires a known type, 2+ labels with matching finite numeric values, and
    at least two distinct values — a chart where every bar is identical
    carries no information, so the pipeline treats it as missing and rebuilds
    one from real metrics.
    """
    if not isinstance(spec, dict):
        return False
    if spec.get("type") not in CHART_SPEC_TYPES:
        return False
    data = spec.get("data")
    if not isinstance(data, dict):
        return False
    labels = data.get("labels")
    values = data.get("values")
    if not isinstance(labels, list) or not isinstance(values, list) or not values:
        return False
    if labels and len(labels) != len(values):
        return False
    if len(values) < 2:
        return False
    try:
        numbers = [float(value) for value in values]
    except (TypeError, ValueError):
        return False
    if not all(math.isfinite(value) for value in numbers):
        return False
    return len(set(numbers)) >= 2


def _has_valid_chart(content: dict[str, Any]) -> bool:
    """Return whether any slide carries a chart_spec the renderer can draw."""
    slides = content.get("slides")
    if not isinstance(slides, list):
        return False
    return any(
        isinstance(slide, dict) and _valid_chart_spec(slide.get("chart_spec"))
        for slide in slides
    )


def _grounded_chart_values(
    spec: Any, rag_context: str | None
) -> bool:
    """Whether every plotted value appears in the research context.

    A small model can return a perfectly shaped chart of invented counts.
    Without a context to check against, the spec is allowed through.
    """
    if not isinstance(rag_context, str) or not rag_context.strip():
        return True
    if not isinstance(spec, dict):
        return False
    data = spec.get("data")
    values = data.get("values") if isinstance(data, dict) else None
    if not isinstance(values, list):
        return False
    context_numbers = {
        float(token.replace(",", "."))
        for token in _NUMBER_TOKEN.findall(rag_context)
    }
    try:
        return all(float(value) in context_numbers for value in values)
    except (TypeError, ValueError):
        return False


def _strip_ungrounded_charts(
    deck: dict[str, Any], rag_context: str | None
) -> None:
    """Drop chart_specs whose plotted values never appear in the context."""
    slides = deck.get("slides")
    if not isinstance(slides, list):
        return
    for slide in slides:
        if not isinstance(slide, dict) or "chart_spec" not in slide:
            continue
        if _grounded_chart_values(slide.get("chart_spec"), rag_context):
            continue
        del slide["chart_spec"]
        print(
            "[PPTX] Removed chart_spec whose values are absent from the "
            "research context.",
            file=sys.stderr,
        )


def _architect_chart_spec(
    supervisor: str,
    template: dict[str, Any],
    query: str,
    rag_context: str | None,
    session_id: str | None = None,
) -> dict[str, Any] | None:
    """Ask the Architect (code worker) for a renderable chart_spec, or None.

    The Architect is the only worker that writes chart code, so when the
    Supervisor's content lacks a chart, the spec is generated here from the
    same RAG context and validated before use.
    """
    chart_blocks = [
        block
        for block in _CHART_BLOCK_PREFERENCE
        if block in template.get("blocks", [])
    ]
    if not chart_blocks:
        return None
    architect = resolve_architect_model(supervisor)
    if not isinstance(architect, str) or not architect.strip():
        return None
    prompt = f"""You are a chart code generator for landscape presentations.
Produce ONE chart_spec for this deck request, using ONLY numeric values that
appear in the research context (heights, spacings, water quantities,
percentages). Never invent numbers.

Request: {query}

Research context:
{rag_context or "(no research context available)"}

Reply with ONLY a JSON object:
{{"type": "bar|line|pie|scatter|area", "title": "...", "unit": "...", "data": {{"labels": ["..."], "values": [0]}}}}
2-8 labels, one finite number per label.
"""
    if session_id:
        from worker_context import build_scratchpad_prompt

        scratchpad = build_scratchpad_prompt(session_id, "Architect")
        if scratchpad:
            prompt = f"{scratchpad}\n\n{prompt}"
    step_start = time.monotonic()
    try:
        response = ollama.chat(
            model=architect.strip(),
            messages=[{"role": "user", "content": prompt}],
            think=False,
            format="json",
            options={"num_predict": 512, "temperature": 0.1, "num_ctx": 8192},
            stream=False,
        )
        spec = _content_from_response(response)
    except Exception as error:  # noqa: BLE001 - chart is best-effort
        _log(
            f"Architect chart generation failed ({type(error).__name__}): {error}"
        )
        return None
    _log(
        f"Architect chart_spec generated in {time.monotonic() - step_start:.1f}s "
        f"({architect.strip()})"
    )
    if not _valid_chart_spec(spec):
        _log("Architect returned an invalid chart_spec; discarding it.")
        return None
    if not _grounded_chart_values(spec, rag_context):
        _log(
            "Architect chart_spec used values absent from the research "
            "context; discarding it."
        )
        return None
    return spec


def _height_chart_spec(query: str) -> dict[str, Any] | None:
    """Build a mature-height bar chart from retrieved plants, or None."""
    try:
        from plant_search import search_plants

        plants = search_plants(query, limit=6)
    except Exception:  # noqa: BLE001 - chart is best-effort
        return None
    csv_rows = _plant_csv_rows()
    labels: list[str] = []
    values: list[float] = []
    for plant in plants:
        latin = str(plant.get("latin_name") or "").strip()
        height = ((csv_rows.get(latin.casefold()) or {}).get("height_m") or "").strip()
        if not latin or not height:
            continue
        try:
            value = float(height.replace(",", "."))
        except ValueError:
            continue
        labels.append(latin)
        values.append(value)
    if len(labels) < 2:
        return None
    return {
        "type": "bar",
        "title": "Hauteur à maturité (m)" if _is_french_query(query) else "Mature height (m)",
        "unit": "m",
        "data": {"labels": labels, "values": values},
    }
