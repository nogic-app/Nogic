"""Pillow-rendered plant palette cards for landscape presentations."""

from __future__ import annotations

import math
from typing import Any
from urllib.parse import urlparse

from markdown_clean import clean
from pillow_assets import (
    CARD_PANEL_RATIO,
    CARD_RADIUS,
    CARD_SIZE,
    _fit_font,
    _saved,
    _truncate,
    _wrap_text,
    palette_colors,
    pil_font,
)


def _droplet(draw: Any, x: float, y: float, size: float, color: str) -> None:
    """Draw a calm water droplet icon inside a square box."""
    radius = size * 0.30
    center_x = x + size / 2
    center_y = y + size * 0.64
    draw.ellipse(
        (center_x - radius, center_y - radius, center_x + radius, center_y + radius),
        fill=color,
    )
    draw.polygon(
        [
            (center_x, y),
            (center_x - radius * 0.92, center_y),
            (center_x + radius * 0.92, center_y),
        ],
        fill=color,
    )


def _sun(draw: Any, x: float, y: float, size: float, color: str) -> None:
    """Draw a sun icon with eight rays inside a square box."""
    center_x, center_y = x + size / 2, y + size / 2
    radius = size * 0.24
    draw.ellipse(
        (center_x - radius, center_y - radius, center_x + radius, center_y + radius),
        fill=color,
    )
    ray_start = radius + size * 0.07
    ray_end = radius + size * 0.18
    width = max(2, int(size * 0.06))
    for index in range(8):
        angle = math.pi / 4 * index
        draw.line(
            (
                center_x + math.cos(angle) * ray_start,
                center_y + math.sin(angle) * ray_start,
                center_x + math.cos(angle) * ray_end,
                center_y + math.sin(angle) * ray_end,
            ),
            fill=color,
            width=width,
        )


def _detail_row(
    draw: Any,
    icon: str,
    label: str,
    value: str,
    x: float,
    y: float,
    width: float,
    colors: dict[str, str],
) -> float:
    """Draw one icon + label + value row; return the next row's Y position."""
    icon_size = 42
    if icon == "water":
        _droplet(draw, x, y + 4, icon_size, colors["primary"])
    else:
        _sun(draw, x, y + 4, icon_size, colors["primary"])
    text_x = x + icon_size + 22
    draw.text((text_x, y - 4), label, font=pil_font(21), fill=colors["muted"])
    draw.text(
        (text_x, y + 22),
        value,
        font=_fit_font(draw, value, width - icon_size - 22, 34, 22),
        fill=colors["text"],
    )
    return y + 112


def generate_plant_card(
    plant: dict[str, Any],
    design_token: dict[str, Any],
    output_dir: str,
) -> str:
    """Render one 1200x800 plant palette card and return its PNG path.

    Left 40% is a forest panel carrying the Latin name in a white serif; the
    right 60% holds the common name, water need, sun exposure, and the
    recorded source. Missing values are shown as "Not recorded" rather than
    guessed. The PNG keeps rounded corners through an alpha channel.
    """
    from PIL import Image, ImageDraw

    if not isinstance(plant, dict):
        raise TypeError("Plant card data must be an object.")
    latin = str(clean(str(plant.get("latin_name") or "").strip()) or "")
    if not latin:
        raise ValueError("Plant cards require a latin_name.")
    common = str(clean(str(plant.get("common_name") or "").strip()) or latin)
    water = str(clean(str(plant.get("water_need") or "").strip()) or "Not recorded")
    sun = str(clean(str(plant.get("sun_exposure") or "").strip()) or "Not recorded")
    mature_height = str(plant.get("mature_height") or "").strip()
    source_url = clean(
        str(plant.get("source_url") or plant.get("source") or "").strip()
    )
    if not source_url.startswith(("http://", "https://")):
        source_url = ""
    source_name = clean(str(plant.get("source_name") or "").strip())
    if source_url:
        domain = urlparse(source_url).netloc.lower().removeprefix("www.")
        source = (
            f"Source: {source_name or 'Verified plant table'}"
            + (f" · {domain}" if domain else "")
        )
    else:
        source = "Source: Verified plant table"

    colors = palette_colors(design_token)
    width, height = CARD_SIZE
    card = Image.new("RGBA", CARD_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(card)
    draw.rounded_rectangle(
        (0, 0, width - 1, height - 1),
        radius=CARD_RADIUS,
        fill=colors["background"],
    )

    panel_width = int(width * CARD_PANEL_RATIO)
    draw.rounded_rectangle(
        (0, 0, panel_width, height - 1),
        radius=CARD_RADIUS,
        fill=colors["primary"],
    )
    draw.rectangle(
        (panel_width - CARD_RADIUS, 0, panel_width, height - 1),
        fill=colors["primary"],
    )

    # Left panel: small label plus the botanical name in a white serif.
    panel_pad = 52
    panel_text_width = panel_width - panel_pad * 2
    draw.text(
        (panel_pad, 64),
        "LATIN NAME",
        font=pil_font(20),
        fill=colors["accent"],
    )
    latin_font = pil_font(56, serif=True)
    latin_lines = _wrap_text(draw, latin, latin_font, panel_text_width)
    while len(latin_lines) > 3 and latin_font.size > 34:
        latin_font = pil_font(latin_font.size - 4, serif=True)
        latin_lines = _wrap_text(draw, latin, latin_font, panel_text_width)
    latin_lines = _truncate(latin_lines, 3)
    line_height = latin_font.size + 18
    block_height = max(1, len(latin_lines)) * line_height
    text_y = (height - block_height) / 2
    for index, line in enumerate(latin_lines):
        draw.text(
            (panel_pad, text_y + index * line_height),
            line,
            font=latin_font,
            fill="#FFFFFF",
        )
    draw.text(
        (panel_pad, height - 84),
        "Nogic / plant palette",
        font=pil_font(18),
        fill=colors["accent"],
    )

    # Right panel: common name, water, sun, source.
    right_x = panel_width + 56
    right_width = width - right_x - 52
    draw.text(
        (right_x, 62),
        "COMMON NAME",
        font=pil_font(20),
        fill=colors["muted"],
    )
    common_font = _fit_font(draw, common, right_width, 62, 30)
    common_lines = _truncate(
        _wrap_text(draw, common, common_font, right_width), 2
    )
    for index, line in enumerate(common_lines):
        draw.text(
            (right_x, 92 + index * (common_font.size + 10)),
            line,
            font=common_font,
            fill=colors["text"],
        )

    row_y = 292
    row_y = _detail_row(
        draw, "water", "WATER NEED", water, right_x, row_y, right_width, colors
    )
    _detail_row(
        draw, "sun", "SUN EXPOSURE", sun, right_x, row_y, right_width, colors
    )
    if mature_height:
        draw.text(
            (right_x, 510),
            "MATURE HEIGHT",
            font=pil_font(20),
            fill=colors["muted"],
        )
        draw.text(
            (right_x, 536),
            mature_height,
            font=pil_font(28),
            fill=colors["text"],
        )

    if source:
        draw.line(
            (right_x, height - 132, width - 52, height - 132),
            fill=colors["accent"],
            width=2,
        )
        source_font = pil_font(18)
        source_lines = _wrap_text(draw, source, source_font, right_width)
        for index, line in enumerate(_truncate(source_lines, 2)):
            draw.text(
                (right_x, height - 112 + index * 25),
                line,
                font=source_font,
                fill=colors["muted"],
            )

    return _saved(card, output_dir)
