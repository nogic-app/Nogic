"""Visual slide blocks: charts, image grids, stat cards, and hero images.

Every block here reserves its slot, draws a real visual when one exists, and
collapses the slot into text when it does not.
"""

from __future__ import annotations

import sys
from typing import Any

from pptx_primitives import (
    add_text,
    local_asset,
    slide_text_lines,
    strings,
)
from pptx_visual_assets import (
    render_chart_image,
    render_mood_board_image,
    render_stat_cards_image,
)
from pptx_visuals import (
    collapse_visual_slot,
    reserve_visual_slot,
)


def _chart_text_lines(spec: Any) -> list[str]:
    """Text replacement for a chart that could not be drawn at all."""
    if not isinstance(spec, dict):
        return []
    data = spec.get("data")
    if not isinstance(data, dict):
        return []
    labels = strings(data.get("labels"))
    values = data.get("values")
    if not isinstance(values, list):
        return []
    unit = str(spec.get("unit") or "").strip()
    suffix = f" {unit}" if unit else ""
    lines: list[str] = []
    for index, value in enumerate(values):
        label = labels[index] if index < len(labels) else f"Item {index + 1}"
        formatted = f"{value:g}" if isinstance(value, float) else str(value)
        lines.append(f"• {label}: {formatted}{suffix}")
    return lines[:8]


def _chart_box(chart_position: Any) -> tuple[float, float, float, float]:
    if chart_position == "left":
        return (0.45, 1.35, 7.3, 5.3)
    if chart_position == "center":
        return (1.1, 1.35, 11.1, 5.3)
    return (5.55, 1.35, 7.3, 5.3)


def render_chart_slide(
    slide: Any,
    item: dict[str, Any],
    block_id: str,
    slots: dict[str, Any],
    colors: dict[str, str],
    font: str,
    token: dict[str, Any],
    output_dir: str,
) -> None:
    """Chart slides: real chart, template fallback, else a text-only layout."""
    spec = item.get("chart_spec")
    chart_slot = slots.get("chart")
    chart_position = chart_slot.get("position") if isinstance(chart_slot, dict) else None
    chart_box = _chart_box(chart_position)
    stacked = chart_position == "center"
    bullet_slot = slots.get("bullets")
    bullet_position = (
        bullet_slot.get("position") if isinstance(bullet_slot, dict) else None
    )
    max_items = (
        int(bullet_slot.get("max_items", 5)) if isinstance(bullet_slot, dict) else 5
    )
    bullets = strings(item.get("bullets", []))[:max_items]
    reserve_visual_slot(slide, block_id, chart_box, stacked=stacked)
    bullet_shape = None
    if not stacked:
        bullet_x = 8.0 if bullet_position == "right" else 0.55
        bullet_shape = add_text(
            slide,
            "\n".join(f"• {text[:120]}" for text in bullets),
            (bullet_x, 1.8, 4.7, 4.7),
            18,
            colors["text"],
            font,
            track=True,
        )
    # The slide heading already names the chart; do not repeat it in-plot.
    show_title = not str(item.get("heading") or "").strip()
    if render_chart_image(
        slide, block_id, spec, chart_box, token, output_dir, show_title=show_title
    ):
        return
    if bullet_shape is None:
        lines = _chart_text_lines(spec) or slide_text_lines(item)
        if lines:
            add_text(
                slide,
                "\n".join(lines),
                (0.85, 1.9, 11.6, 4.6),
                20,
                colors["text"],
                font,
                track=True,
            )
    print(
        f"[PPTX] Chart unavailable for {block_id!r}; collapsing visual slot.",
        file=sys.stderr,
    )
    collapse_visual_slot(slide, block_id)


def render_image_grid(
    slide: Any,
    item: dict[str, Any],
    block_id: str,
    slots: dict[str, Any],
    colors: dict[str, str],
    font: str,
    token: dict[str, Any],
    output_dir: str,
) -> None:
    """Image grids: a real collage, else a text-only layout in the same area."""
    image_slot = slots.get("images")
    count = int(image_slot.get("count", 6)) if isinstance(image_slot, dict) else 6
    images = [
        path for path in strings(item.get("images", [])) if local_asset(path)
    ][:count]
    grid_box = (0.6, 1.25, 12.1, 5.8)
    reserve_visual_slot(slide, block_id, grid_box, stacked=True)
    if render_mood_board_image(slide, block_id, images, grid_box, token, output_dir):
        return
    print(
        "[PPTX] Image grid has no usable assets; collapsing visual slot.",
        file=sys.stderr,
    )
    lines = slide_text_lines(item)
    if lines:
        add_text(
            slide,
            "\n".join(lines),
            (0.8, 1.45, 11.7, 5.1),
            19,
            colors["text"],
            font,
            track=True,
        )
    collapse_visual_slot(slide, block_id)


def render_stat_cards(
    slide: Any,
    item: dict[str, Any],
    block_id: str,
    colors: dict[str, str],
    font: str,
    token: dict[str, Any],
    output_dir: str,
) -> None:
    """Stat cards: rendered figures, else the same figures as plain text."""
    stats = item.get("stats", item.get("cards"))
    valid = (
        isinstance(stats, list)
        and 2 <= len(stats) <= 4
        and all(isinstance(stat, dict) for stat in stats)
    )
    card_box = (0.6, 1.35, 12.1, 5.5)
    reserve_visual_slot(slide, block_id, card_box, stacked=True)
    if valid and render_stat_cards_image(
        slide, block_id, stats[:4], card_box, token, output_dir
    ):
        return
    if not valid:
        print(
            "[PPTX] Stat card slide missing valid stats; using text instead.",
            file=sys.stderr,
        )
    fallback_lines: list[str] = []
    if isinstance(stats, list):
        for stat in stats:
            if isinstance(stat, dict):
                value = str(stat.get("value", "")).strip()
                label = str(stat.get("label", "")).strip()
                detail = str(stat.get("detail", "")).strip()
                line = f"• {value} {label}".strip(" •")
                if detail:
                    line += f" - {detail}"
                fallback_lines.append(line)
            elif isinstance(stat, str) and stat.strip():
                fallback_lines.append(f"• {stat.strip()}")
    if fallback_lines:
        add_text(
            slide,
            "\n".join(fallback_lines),
            (0.8, 1.4, 11.7, 5.4),
            17,
            colors["text"],
            font,
            track=True,
        )
    collapse_visual_slot(slide, block_id)
