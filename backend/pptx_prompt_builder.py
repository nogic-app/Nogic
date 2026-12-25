"""Build structured PPTX prompts and retrieve their grounding context."""

from __future__ import annotations

import json
import re
import sys
from typing import Any

from pptx_plants import plant_csv_rows as _plant_csv_rows
from pptx_slide_planner import template_block_plan
from template_registry import get_layout_block


def _log(message: str) -> None:
    """Print a timestamped PPTX progress log line to stderr."""
    print(f"[PPTX] {message}", file=sys.stderr)


def build_content_prompt(
    template: dict[str, Any],
    user_query: str,
    rag_context: str | None = None,
    block_plan: list[str] | None = None,
    session_id: str | None = None,
    language: str = "",
) -> str:
    """Build the LLM prompt for structured content matching template blocks."""
    plan = block_plan or template_block_plan(template)
    requested = re.search(
        r"(\d+)\s*[- ]?\s*slides?\b", str(user_query or ""), re.IGNORECASE
    )
    if requested:
        count_rule = (
            f"Generate EXACTLY {int(requested.group(1))} slides. "
            "The requested count is mandatory; do not return six slides by default."
        )
    else:
        count_rule = "When no count is requested, create 8-10 substantive slides."
    language_name = {
        "fr": "French",
        "en": "English",
        "ar": "Arabic",
        "es": "Spanish",
    }.get(language, "the user's language")
    plan_section = ""
    if plan:
        plan_section = (
            "\nSlide order for this template (keep this sequence; skip a block "
            "only when the research context gives it no grounded content):\n"
            + " -> ".join(plan)
            + "\n"
        )
    block_specs = []
    for block_id in template["blocks"]:
        block = get_layout_block(block_id)
        block_specs.append({
            "id": block_id,
            "name": block["name"],
            "slots": block["slots"],
        })
    rag_section = f"""
RESEARCH CONTEXT (ground ALL content in this material):
{rag_context}

Requirements when using the research context:
- Use ONLY facts that appear in the research context. Do not invent facts, studies,
  authors, or universities.
- Cite the research context where a slide is grounded in it, and keep any references
  or credit attribution limited to sources actually present in the research context.
- Prefer concrete data from the research context over general advice.
""" if rag_context else ""
    prompt = f"""You are a landscape architecture presentation expert.
Generate a structured slide deck for: {user_query}

CRITICAL LANGUAGE RULE: The user asked in {language_name}. ALL slide headings, subheadings, body text, bullet points, and captions MUST be in {language_name}. Do NOT translate to English when the request is French or Arabic. If the user wrote in French, write in French. If in Arabic, write in Arabic. Failure to preserve language is a critical bug.

Topic detection:
- If the user asks about PLANTS (species, planting, flora), use plant-focused blocks.
- If the user asks about LAW (zoning, setbacks, permits), use legal-reference blocks.
- If the user asks about SITES (locations, cities, regions, "landscape in X"), use hero_image + site_context blocks.
- If the user asks about PROCESS or DESIGN (methodology, principles, workflow), use text + quote blocks.
- If the user asks about DATA (statistics, measurements, comparisons), use chart blocks.
- Do NOT default to plants unless the user's query mentions plants.

For hero_image_left, hero_image_right, and hero_image_full_bleed_overlay blocks:
- You MUST include a "body" field with 2-3 sentences of substantive content (60-200 chars).
- Do NOT leave the body empty - the slide will look incomplete.
- The body should explain or add context to the image, not just restate the heading.

For landscape in the requested location, produce content about that location's geography, climate, parks, gardens, and urban landscape using hero_image_left, two_column_text, and hero_image_full_bleed_overlay blocks. Use plant_card_grid only if flora is requested.

MANDATORY: If the user mentions "images", "photos", "pictures", "visuals", "illustrated", "avec des images", or "بصور":
- You MUST include at least 2 "hero_image_left" or "hero_image_right" blocks.
- Each hero block MUST have an "image_query" field (3-5 English words, no punctuation).
- Do NOT replace hero blocks with text-only blocks.
Failure to include hero blocks when the user requested images will result in rejection.

Use `\n` for line breaks, NOT `<br>` tags.

Output ONLY valid JSON with this schema:
{{
  "slides": [
    {{"block": "<registered_block_id>", "heading": "...", "subheading": "...", ...}}
  ]
}}

Use only the registered blocks and slots below. {count_rule} Do not force every
available block into the deck. Structure rules:
- The LAST slide must be the credits slide (block "credits_sources") whenever
  the template offers it. Reserve one slide slot for credits even when the user
  does not ask for them, and populate its "credits" list with only sources from
  the research context.
- When the template offers chart blocks and the research context contains
  measurable data, at least one middle slide must be a chart slide
  (chart_left_bullets_right, chart_right_bullets_left, or
  full_width_chart) with a "chart_spec" built ONLY from numeric values found in
  the research context (heights, spacings, water quantities, gradients,
  percentages, counts). Never invent numbers. Chart slides count toward the
  requested slide count.
- The remaining slides are content slides. When the request is plant-focused,
  include at least one specific plant name and one specific metric in the
  main text fields. For site, geography, climate, law, process, or data
  requests, keep the content grounded in that topic instead of adding plants.

CRITICAL - plant slides vs measurable-data slides:
- For slides about specific plants (identification, comparison, palette):
  use block "plant_card_grid" (NOT chart_left_bullets_right) and include
  "plants": [{{"latin_name": "...", "common_name": "...",
  "water_need": "...", "sun_exposure": "...", "mature_height": "...",
  "native_to": "...", "notes": "...", "source": "..."}}].
  Keep these fields separate. Never combine water, sun, and height in one string.
  Do NOT include chart_spec on a plant slide.
- For slides about MEASURABLE DATA (water consumption, costs, timelines):
  use a chart block with a chart_spec built from the research context.
- Use "mood_board" only when the user supplied local image files.

For image blocks (hero_image_left, hero_image_right,
hero_image_full_bleed_overlay), include "image_query": a 3-5 word English
search term that describes the ideal photo. Search engines work better in
English even when the deck is French or Arabic. Example:
{{"block": "hero_image_left", "heading": "...",
"image_query": "drought tolerant garden mediterranean"}}
CRITICAL: The "image_query" field must reference the SAME location as the
deck's title. Use the requested location and do NOT mix locations from the
RAG context.
For plant_card_grid blocks, do NOT include image_query: plant cards are
drawn locally, not photographed. For map slots, use only a local asset path
supplied by the user; never invent file paths or URLs. A slide with no usable
asset is rendered as a clean text-only layout, so every slide must carry
substantive text of its own.
When the user has NOT supplied local image files, never select image_grid_2x2,
image_grid_3x2, or mood_board; use two_column_text, plant_card_grid, chart,
stat_cards, numbered_steps, pull_quote, or hero blocks with substantive body
text instead.
{plan_section}
Registered blocks and their slots:
{json.dumps(block_specs, ensure_ascii=False, indent=2)}

For charts, include:
  "chart_spec": {{"type": "bar|line|pie|scatter|area", "title": "...", "data": {{"labels": [...], "values": [...]}}}}
{rag_section}
Do not invent data. Never write placeholder copy such as "data not provided"
into slide text; leave the field out and the renderer adapts the layout.
"""
    if session_id:
        from worker_context import build_scratchpad_prompt

        scratchpad = build_scratchpad_prompt(session_id, "Supervisor")
        if scratchpad:
            return f"{scratchpad}\n\n{prompt}"
    return prompt


def _format_plant_cards(plants: list[dict[str, Any]]) -> str:
    """Render plant records as compact, metric-rich context lines."""
    csv_rows = _plant_csv_rows()
    lines: list[str] = []
    for plant in plants:
        latin = str(plant.get("latin_name") or "").strip()
        if not latin:
            continue
        details: list[str] = []
        water = str(plant.get("water_need") or "").strip()
        if water:
            details.append(f"water need: {water}")
        sun = str(plant.get("sun_exposure") or "").strip()
        if sun:
            details.append(f"sun exposure: {sun}")
        height = (csv_rows.get(latin.casefold()) or {}).get("height_m", "") or ""
        height = height.strip()
        if height:
            details.append(f"mature height: {height} m")
        if plant.get("native_to_morocco"):
            details.append("native flora")
        line = f"- {latin}"
        common = str(plant.get("common_name") or "").strip()
        if common:
            line += f" ({common})"
        if details:
            line += ": " + ", ".join(details)
        quote = str(plant.get("source_quote") or "").strip()
        if quote:
            line += f" - {quote[:220]}"
        url = str(plant.get("source_url") or "").strip()
        if url:
            line += f" [{url}]"
        lines.append(line)
    return "\n".join(lines)


def _retrieve_rag_context(query: str) -> str:
    """Gather the LA knowledge base plus plant-database hits for the query.

    This is the single context string used both in the content prompt and in
    the credits validation, so credits can only cite material the model
    actually received.
    """
    parts: list[str] = []
    try:
        from la_retriever import format_la_context, retrieve_la_context

        block = format_la_context(retrieve_la_context(query), query)
        if block:
            parts.append(block)
    except Exception as error:  # noqa: BLE001 - RAG is best-effort for skills
        _log(f"LA retrieval failed ({type(error).__name__}): {error}")
    try:
        from plant_search import search_plants

        plants = search_plants(query, limit=8)
        if plants:
            card_text = _format_plant_cards(plants)
            if card_text:
                parts.append(
                    "Plant database (Nogic plant library) results for this "
                    f"presentation:\n{card_text}"
                )
    except Exception as error:  # noqa: BLE001 - RAG is best-effort for skills
        _log(f"Plant retrieval failed ({type(error).__name__}): {error}")
    return "\n\n".join(parts)
