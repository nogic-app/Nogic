"""Plan PPTX slide sequencing and place renderable chart slides."""

from __future__ import annotations

import sys
from typing import Any

from pptx_chart_grounder import (
    _CHART_BLOCK_PREFERENCE,
    _deck_plant_chart_spec,
    _has_valid_chart,
    _height_chart_spec,
    _valid_chart_spec,
)
from pptx_plants import has_local_images

PPTX_TEMPLATE_PLANS: dict[str, list[str]] = {
    "pptx_default_deck": [
        "title",
        "two_column_text",
        "stat_cards",
        "comparison_table",
        "chart_left_bullets_right",
        "credits_sources",
    ],
    "pptx_client_pitch": [
        "title",
        "section_divider",
        "two_column_text",
        "stat_cards",
        "chart_right_bullets_left",
        "credits_sources",
    ],
    "pptx_site_analysis_deck": [
        "title",
        "map_full_width",
        "stat_cards",
        "chart_left_bullets_right",
        "two_column_text",
        "image_grid_3x2",
        "credits_sources",
    ],
    "pptx_plant_palette": [
        "title",
        "plant_card_grid",
        "full_width_chart",
        "chart_left_bullets_right",
        "two_column_text",
        "stat_cards",
        "credits_sources",
    ],
    "pptx_maintenance_plan": [
        "title",
        "numbered_steps",
        "comparison_table",
        "plant_card_grid",
        "credits_sources",
    ],
}


def template_block_plan(template: dict[str, Any]) -> list[str]:
    """Return the ordered, template-owned blocks for one presentation."""
    blocks = [
        block
        for block in template.get("blocks") or []
        if isinstance(block, str) and block
    ]
    plan = PPTX_TEMPLATE_PLANS.get(str(template.get("id") or ""))
    if not plan:
        return blocks
    ordered = [block for block in plan if block in blocks]
    return ordered or blocks


def _block_of(slide: Any) -> str:
    return str(slide.get("block") or "") if isinstance(slide, dict) else ""


def order_slides(slides: Any, plan: list[str] | None) -> Any:
    """Reorder slides in place to follow ``plan``, title first, credits last.

    Unknown blocks keep their relative order after the planned ones. The
    function never adds or rewrites slide content; it only changes sequence.
    """
    if not isinstance(slides, list) or not plan:
        return slides
    rank = {block: index for index, block in enumerate(plan)}
    entries = list(enumerate(slides))
    title = next((entry for entry in entries if _block_of(entry[1]) == "title"), None)
    credits = next(
        (entry for entry in entries if _block_of(entry[1]) == "credits_sources"),
        None,
    )
    middle = [entry for entry in entries if entry is not title and entry is not credits]
    middle.sort(key=lambda entry: (rank.get(_block_of(entry[1]), len(plan)), entry[0]))
    ordered = ([title] if title else []) + middle + ([credits] if credits else [])
    slides[:] = [slide for _, slide in ordered]
    return slides

def _slide_has_body(slide: dict[str, Any]) -> bool:
    """Whether a slide carries readable content beyond its heading."""
    for key in ("bullets", "left", "right", "body", "text", "content"):
        value = slide.get(key)
        if isinstance(value, str) and value.strip():
            return True
        if isinstance(value, list) and any(
            isinstance(item, str) and item.strip() for item in value
        ):
            return True
    return False


def _prune_empty_chart_slides(
    content: dict[str, Any], chart_blocks: list[str]
) -> None:
    """Remove chart slides that have neither a chart nor any body text.

    When no grounded chart can be built, a chart-block slide renders as a
    heading floating on an empty page. Dropping it is better than shipping a
    blank slide; slides that still carry bullets render as text instead.
    """
    slides = content.get("slides")
    if not isinstance(slides, list):
        return
    kept: list[Any] = []
    for slide in slides:
        if (
            isinstance(slide, dict)
            and slide.get("block") in chart_blocks
            and not _valid_chart_spec(slide.get("chart_spec"))
            and not _slide_has_body(slide)
        ):
            print(
                "[PPTX] Dropped a chart slide with no data and no body text.",
                file=sys.stderr,
            )
            continue
        kept.append(slide)
    slides[:] = kept


def _ensure_chart_slide(
    content: dict[str, Any],
    template: dict[str, Any],
    query: str,
    spec: dict[str, Any] | None = None,
) -> None:
    """Guarantee one real chart slide when the model omitted chart_spec.

    Small models routinely skip or botch the chart instruction. If no slide
    carries a renderable chart_spec and the template offers chart blocks,
    place one: prefer the spec produced by the Architect (chart-code worker),
    otherwise build a chart from retrieved plant metrics. A slide that already
    tries to show a chart (chart block or chart_spec present) is repaired in
    place; otherwise the slide replaces the first image-grid slide (which
    would render empty without local assets) when possible, else is inserted
    before the credits slide.
    """
    slides = content.get("slides")
    if not isinstance(slides, list):
        return
    if _has_valid_chart(content):
        # A valid chart exists; drop broken specs so no slide renders junk.
        for slide in slides:
            if (
                isinstance(slide, dict)
                and slide.get("chart_spec") is not None
                and not _valid_chart_spec(slide.get("chart_spec"))
            ):
                del slide["chart_spec"]
                print(
                    "[PPTX] Removed invalid chart_spec from a slide "
                    "(a valid chart exists elsewhere).",
                    file=sys.stderr,
                )
        return
    chart_blocks = [
        block
        for block in _CHART_BLOCK_PREFERENCE
        if block in template.get("blocks", [])
    ]
    if not chart_blocks:
        return
    if not _valid_chart_spec(spec):
        spec = _height_chart_spec(query) or _deck_plant_chart_spec(content, query)
    if spec is None:
        _prune_empty_chart_slides(content, chart_blocks)
        return
    unit = str(spec.get("unit") or "").strip()
    suffix = f" {unit}" if unit else ""
    bullets = [
        f"{label}: {value}{suffix}"
        for label, value in zip(spec["data"]["labels"], spec["data"]["values"])
    ]
    broken_index = next(
        (
            index
            for index, slide in enumerate(slides)
            if isinstance(slide, dict)
            and (slide.get("block") in chart_blocks or slide.get("chart_spec") is not None)
            and not _valid_chart_spec(slide.get("chart_spec"))
        ),
        None,
    )
    if broken_index is not None:
        # Repair the slide that already intended to show a chart.
        slide = slides[broken_index]
        slide["chart_spec"] = spec
        slide["bullets"] = bullets
        # The replacement spec may plot a different metric than the model
        # intended; label the slide with what the chart actually shows.
        title = str(spec.get("title") or "").strip()
        if title:
            slide["heading"] = title
        print(
            "[PPTX] Repaired slide chart_spec with renderable data.",
            file=sys.stderr,
        )
        return
    chart_slide: dict[str, Any] = {
        "block": chart_blocks[0],
        "heading": str(spec.get("title") or "Data Comparison"),
        "chart_spec": spec,
        "bullets": bullets,
    }
    replace_index = next(
        (
            index
            for index, slide in enumerate(slides)
            if isinstance(slide, dict)
            and slide.get("block") in {"image_grid_2x2", "image_grid_3x2"}
            and not has_local_images(slide)
        ),
        None,
    )
    if replace_index is not None:
        slides[replace_index] = chart_slide
    else:
        insert_index = next(
            (
                index
                for index, slide in enumerate(slides)
                if isinstance(slide, dict) and slide.get("block") == "credits_sources"
            ),
            len(slides),
        )
        slides.insert(insert_index, chart_slide)
    print(
        "[PPTX] Added chart slide (deck had no renderable chart_spec).",
        file=sys.stderr,
    )
