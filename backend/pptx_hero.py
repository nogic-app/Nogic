"""Hero and map slide rendering with image credits."""

from __future__ import annotations

import sys
from typing import Any

from pptx_primitives import (
    add_panel,
    add_text,
    local_asset,
    place_image,
    slide_text_lines,
)
from pptx_visuals import (
    collapse_visual_slot,
    release_visual_slot,
    reserve_visual_slot,
)


def render_hero(
    slide: Any,
    item: dict[str, Any],
    block_id: str,
    colors: dict[str, str],
    font: str,
    token: dict[str, Any],
    heading: str = "",
    subtitle: str = "",
) -> None:
    """Hero and map slides: real image, else the neighbouring text expanded."""
    path = local_asset(item.get("image") or item.get("image_path") or item.get("map"))
    full_bleed = block_id == "hero_image_full_bleed_overlay"
    if full_bleed:
        image_box, text_box = (0, 0, 13.333, 7.5), (0.85, 4.9, 11.6, 1.8)
    elif block_id == "hero_image_left":
        image_box, text_box = (0.6, 1.3, 6.4, 5.3), (7.4, 1.5, 5.2, 4.8)
    elif block_id == "hero_image_right":
        image_box, text_box = (6.2, 1.3, 6.5, 5.3), (0.7, 1.5, 5.1, 4.8)
    else:
        image_box, text_box = (0.7, 1.3, 11.9, 5.2), (0.85, 1.5, 11.65, 4.8)
    stacked = block_id in {"map_full_width", "hero_image_full_bleed_overlay"}
    reserve_visual_slot(slide, block_id, image_box, stacked=stacked)
    credit = str(
        item.get("short_credit")
        or item.get("image_attribution", {}).get("short_credit")
        or item.get("image_credit")
        or ""
    ).strip()
    if path is None:
        print(
            f"[PPTX] No local asset for {block_id!r}; collapsing visual slot.",
            file=sys.stderr,
        )
        if full_bleed and heading.strip():
            add_text(
                slide, heading, (0.8, 0.7, 11.7, 1.0), 30, colors["primary"], font, True
            )
        body = str(item.get("body") or "").strip()
        lines = [body] if body else slide_text_lines(item)
        if lines:
            add_text(
                slide,
                "\n".join(lines),
                text_box,
                17,
                colors["text"],
                font,
                track=True,
            )
        collapse_visual_slot(slide, block_id)
        return
    try:
        print(
            f"[PPTX-DIAG] hero image insert: "
            f"block={block_id}, image_path={path}",
            file=sys.stderr,
            flush=True,
        )
        place_image(slide, path, image_box)
    except OSError as error:
        print(
            f"[PPTX] Image could not be placed ({error}); collapsing visual slot.",
            file=sys.stderr,
        )
        collapse_visual_slot(slide, block_id)
        return
    if full_bleed:
        add_panel(slide, (0, 4.45, 13.333, 3.05), colors["primary"], token)
        if heading.strip():
            add_text(
                slide,
                heading,
                (0.85, 4.7, 11.6, 0.8),
                28,
                colors["background"],
                font,
                True,
            )
        body = subtitle.strip() or str(item.get("body") or "").strip()
        if body:
            add_text(
                slide, body, (0.85, 5.5, 11.6, 1.3), 16, colors["background"], font
            )
        if credit:
            if len(credit) > 54:
                credit = credit[:51].rstrip() + "..."
            add_text(
                slide,
                credit,
                (6.05, 7.0, 6.6, 0.32),
                8,
                colors["accent"],
                font,
                italic=True,
            )
        release_visual_slot(slide, block_id)
        return
    if block_id == "map_full_width":
        add_text(
            slide,
            str(item.get("attribution", "")),
            (0.8, 6.55, 11.7, 0.4),
            11,
            colors["muted"],
            font,
        )
    else:
        add_text(
            slide,
            str(item.get("body", "")),
            text_box,
            17,
            colors["text"],
            font,
        )
    if credit and block_id != "map_full_width":
        if len(credit) > 54:
            credit = credit[:51].rstrip() + "..."
        add_text(
            slide,
            credit,
            (6.05, 6.93, 6.6, 0.32),
            8,
            colors["muted"],
            font,
            italic=True,
        )
    release_visual_slot(slide, block_id)
