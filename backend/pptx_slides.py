"""Slide dispatch for template-driven presentations."""

from __future__ import annotations

import sys
from typing import Any

from document_context import UNSPECIFIED, formatted_date
from pptx_blocks import (
    render_chart_slide,
    render_image_grid,
    render_stat_cards,
)
from pptx_hero import render_hero
from pptx_plant_blocks import render_plant_card_grid
from pptx_primitives import (
    add_panel,
    add_text,
    font_name,
    palette,
    rgb,
    slide_text_lines,
    strings,
)
from template_registry import get_layout_block

CHART_BLOCKS = {
    "chart_left_bullets_right",
    "chart_right_bullets_left",
    "full_width_chart",
}
IMAGE_GRID_BLOCKS = {"image_grid_2x2", "image_grid_3x2", "mood_board"}
PLANT_BLOCK = "plant_card_grid"
HERO_BLOCKS = {
    "hero_image_left",
    "hero_image_right",
    "hero_image_full_bleed_overlay",
    "map_full_width",
}


def _block_slots(template: dict[str, Any], block_id: Any) -> dict[str, Any]:
    """Return the registered slot definitions for a slide block."""
    if isinstance(block_id, str) and block_id in template["blocks"]:
        block = get_layout_block(block_id)
        slots = block.get("slots", {})
        if not isinstance(slots, dict):
            raise TypeError(f"Layout block {block_id!r} has invalid slots.")
        return slots
    # The model occasionally invents a block id; render it as text instead of
    # failing the whole deck.
    print(
        f"[PPTX] Unregistered layout block {block_id!r}; rendering as text.",
        file=sys.stderr,
    )
    return {}


def render_numbered_steps(
    slide: Any,
    item: dict[str, Any],
    colors: dict[str, str],
    font: str,
) -> bool:
    """Draw a vertical numbered sequence; False when it has nothing to draw."""
    raw_steps = item.get("steps")
    steps = raw_steps if isinstance(raw_steps, list) else []
    entries: list[tuple[str, str]] = []
    for step in steps[:6]:
        if isinstance(step, dict):
            label = str(step.get("heading") or step.get("title") or "").strip()
            body = str(
                step.get("body") or step.get("detail") or step.get("text") or ""
            ).strip()
        elif isinstance(step, (str, int, float)):
            label, body = "", str(step).strip()
        else:
            continue
        if label or body:
            entries.append((label[:55], body[:180]))
    if not entries:
        return False
    row_height = 5.5 / len(entries)
    top = 1.35
    for index, (label, body) in enumerate(entries, start=1):
        add_text(
            slide,
            f"{index:02d}",
            (0.6, top + 0.02, 0.9, 0.5),
            22,
            colors["primary"],
            font,
            True,
        )
        if label:
            add_text(
                slide,
                label,
                (1.55, top, 10.9, 0.45),
                18,
                colors["primary"],
                font,
                True,
            )
        body_top = top + 0.42 if label else top
        if body:
            add_text(
                slide,
                body,
                (1.55, body_top, 10.9, max(0.5, row_height - 0.5)),
                14,
                colors["text"],
                font,
            )
        top += row_height
    return True


def render_slide(
    presentation: Any,
    item: dict[str, Any],
    template: dict[str, Any],
    token: dict[str, Any],
    output_dir: str,
    user_name: str = "",
    current_date: str = "",
) -> None:
    """Render one structured slide item onto a new presentation slide."""
    from pptx.enum.text import PP_ALIGN

    block_id = item.get("block")
    slots = _block_slots(template, block_id)
    colors = palette(token)
    font = font_name(token)
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(colors["background"])
    heading_slot = slots.get("heading")
    max_chars = (
        int(heading_slot.get("max_chars", 90))
        if isinstance(heading_slot, dict)
        else 90
    )
    heading = str(item.get("heading", ""))[:max_chars]
    subtitle = str(item.get("subheading", item.get("subtitle", "")))
    if block_id == "credits_sources" and not heading.strip():
        heading = "Sources & Credits"

    if block_id == "title":
        if heading.strip():
            add_text(
                slide,
                heading,
                (1.1, 2.4, 11.1, 1.15),
                34,
                colors["primary"],
                font,
                True,
                PP_ALIGN.CENTER,
            )
        if subtitle.strip():
            add_text(
                slide,
                subtitle,
                (1.2, 3.7, 10.9, 0.7),
                20,
                colors["muted"],
                font,
                False,
                PP_ALIGN.CENTER,
            )
        identity = (
            f"Prepared by: {user_name or UNSPECIFIED}\n"
            f"Date: {current_date or formatted_date()}"
        )
        add_text(
            slide,
            identity,
            (1.2, 4.45, 10.9, 0.9),
            14,
            colors["muted"],
            font,
            False,
            PP_ALIGN.CENTER,
        )
        return
    if block_id == "section_divider":
        slide.background.fill.fore_color.rgb = rgb(colors["primary"])
        add_text(slide, heading, (1.1, 2.7, 11.1, 1.1), 32, colors["background"], font, True)
        if subtitle.strip():
            add_text(slide, subtitle, (1.2, 4.0, 10.5, 0.9), 18, colors["background"], font)
        return

    full_bleed = block_id == "hero_image_full_bleed_overlay"
    if heading.strip() and not full_bleed:
        add_text(
            slide, heading, (0.65, 0.35, 12.0, 0.7), 25, colors["primary"], font, True
        )
    if block_id in CHART_BLOCKS:
        render_chart_slide(
            slide, item, block_id, slots, colors, font, token, output_dir
        )
        return
    if block_id in IMAGE_GRID_BLOCKS:
        render_image_grid(
            slide, item, block_id, slots, colors, font, token, output_dir
        )
        return
    if block_id == PLANT_BLOCK:
        render_plant_card_grid(
            slide, item, block_id, slots, colors, font, token, output_dir
        )
        return
    if block_id == "stat_cards":
        render_stat_cards(slide, item, block_id, colors, font, token, output_dir)
        return
    if block_id == "credits_sources":
        image_credits = strings(item.get("image_credits", []))[:8]
        sources = strings(item.get("credits", item.get("sources", [])))[
            : 8 if image_credits else 12
        ]
        lines = [f"• {source[:240]}" for source in sources]
        if image_credits:
            lines.append("")
            lines.append("Images:")
            lines.extend(f"• {credit[:240]}" for credit in image_credits)
        add_text(
            slide,
            "\n".join(lines),
            (0.9, 1.35, 11.5, 5.2),
            15 if image_credits else 17,
            colors["text"],
            font,
        )
        attribution = str(item.get("attribution", ""))
        if attribution:
            add_text(slide, attribution[:240], (0.9, 6.55, 11.5, 0.45), 11, colors["muted"], font)
        return
    if block_id == "two_column_text":
        add_panel(slide, (0.55, 1.25, 5.95, 5.7), colors["accent"], token)
        add_panel(slide, (6.8, 1.25, 5.95, 5.7), colors["accent"], token)
        add_text(slide, str(item.get("left_heading", "")), (0.7, 1.35, 5.7, 0.5), 19, colors["primary"], font, True)
        add_text(slide, str(item.get("left_body", "")), (0.7, 1.95, 5.7, 4.8), 16, colors["text"], font)
        add_text(slide, str(item.get("right_heading", "")), (6.9, 1.35, 5.7, 0.5), 19, colors["primary"], font, True)
        add_text(slide, str(item.get("right_body", "")), (6.9, 1.95, 5.7, 4.8), 16, colors["text"], font)
        return
    if block_id in HERO_BLOCKS:
        render_hero(
            slide, item, block_id, colors, font, token, heading, subtitle
        )
        return
    if block_id == "numbered_steps" and render_numbered_steps(
        slide, item, colors, font
    ):
        return
    if block_id == "pull_quote":
        add_text(
            slide,
            str(item.get("quote", "")),
            (1.0, 2.0, 11.3, 2.4),
            27,
            colors["primary"],
            font,
            False,
            PP_ALIGN.CENTER,
        )
        add_text(
            slide,
            str(item.get("attribution", "")),
            (1.2, 4.7, 10.9, 0.6),
            15,
            colors["muted"],
            font,
            False,
            PP_ALIGN.CENTER,
        )
        return

    lines = slide_text_lines(item)
    if lines:
        add_text(
            slide,
            "\n".join(lines),
            (0.8, 1.4, 11.7, 5.4),
            17,
            colors["text"],
            font,
        )
