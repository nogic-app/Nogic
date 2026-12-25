"""Plant palette slide block: two to four Pillow-drawn species cards."""

from __future__ import annotations

import sys
from typing import Any

from pptx_primitives import add_text
from pptx_visual_assets import render_plant_card_grid_image
from pptx_visuals import collapse_visual_slot, reserve_visual_slot


def _plant_lines(plants: list[dict[str, Any]]) -> list[str]:
    """Text replacement that keeps every recorded plant field visible."""
    lines: list[str] = []
    for plant in plants:
        latin = str(plant.get("latin_name") or "").strip()
        if not latin:
            continue
        common = str(plant.get("common_name") or "").strip()
        title = f"{latin} ({common})" if common else latin
        lines.append(f"• {title}")
        water = str(plant.get("water_need") or "").strip()
        sun = str(plant.get("sun_exposure") or "").strip()
        details = []
        if water:
            details.append(f"water: {water}")
        if sun:
            details.append(f"sun: {sun}")
        if details:
            lines.append("   " + " · ".join(details))
        source = str(plant.get("source") or plant.get("source_url") or "").strip()
        if source:
            lines.append(f"   {source[:150]}")
    return lines


def render_plant_card_grid(
    slide: Any,
    item: dict[str, Any],
    block_id: str,
    slots: dict[str, Any],
    colors: dict[str, str],
    font: str,
    token: dict[str, Any],
    output_dir: str,
) -> None:
    """Plant cards: rendered cards, else the same recorded data as text."""
    plant_slot = slots.get("plants")
    max_items = (
        int(plant_slot.get("max_items", 4)) if isinstance(plant_slot, dict) else 4
    )
    raw_plants = item.get("plants")
    plants = (
        [
            plant
            for plant in raw_plants
            if isinstance(plant, dict) and str(plant.get("latin_name") or "").strip()
        ][:max_items]
        if isinstance(raw_plants, list)
        else []
    )
    grid_box = (0.6, 1.25, 12.13, 5.9)
    reserve_visual_slot(slide, block_id, grid_box, stacked=True)
    if 2 <= len(plants) <= 4 and render_plant_card_grid_image(
        slide, block_id, plants, grid_box, token, output_dir
    ):
        return
    if len(plants) < 2:
        print(
            "[PPTX] Plant card slide has fewer than two plants; using text.",
            file=sys.stderr,
        )
    lines = _plant_lines(plants)
    if lines:
        add_text(
            slide,
            "\n".join(lines),
            (0.8, 1.4, 11.7, 5.5),
            17,
            colors["text"],
            font,
            track=True,
        )
    print(
        f"[PPTX] Plant cards unavailable for {block_id!r}; collapsing visual slot.",
        file=sys.stderr,
    )
    collapse_visual_slot(slide, block_id)
