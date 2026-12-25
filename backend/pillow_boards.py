"""Pillow-drawn image boards and stat cards for presentations."""

from __future__ import annotations

import math
from typing import Any

from markdown_clean import clean
from pillow_assets import (
    CARD_CREAM,
    CARD_SHADOW,
    _fit_font,
    _saved,
    _text_width,
    _truncate,
    _wrap_text,
    palette_colors,
    pil_font,
)


def generate_mood_board(
    images: list[str],
    design_token: dict[str, Any],
    output_dir: str,
) -> str:
    """Create a 1600x1200 image collage with 8px white borders and shadows.

    The grid adapts to the number of images: one, a 2-up row, a 2x2 board, or
    a 3x2 board. Each picture is cropped to its cell (never stretched).
    """
    from PIL import Image, ImageDraw, ImageOps

    if not images or len(images) > 6:
        raise ValueError("A mood board requires between one and six image paths.")
    width, height = 1600, 1200
    gap, margin, border = 20, 20, 8
    columns = 1 if len(images) == 1 else (2 if len(images) <= 4 else 3)
    rows = math.ceil(len(images) / columns)
    cell_width = (width - margin * 2 - gap * (columns - 1)) // columns
    cell_height = (height - margin * 2 - gap * (rows - 1)) // rows
    board = Image.new("RGB", (width, height), CARD_CREAM)
    draw = ImageDraw.Draw(board)
    for index, image_path in enumerate(images):
        x = margin + (index % columns) * (cell_width + gap)
        y = margin + (index // columns) * (cell_height + gap)
        # One-pixel grey shadow, then the white mount, then the photo.
        draw.rectangle(
            (x + 1, y + 2, x + cell_width, y + cell_height + 1),
            fill=CARD_SHADOW,
        )
        draw.rectangle(
            (x, y, x + cell_width - 1, y + cell_height - 1),
            fill="#FFFFFF",
        )
        with Image.open(image_path) as source:
            photo = ImageOps.fit(
                source.convert("RGB"),
                (cell_width - border * 2, cell_height - border * 2),
                method=Image.Resampling.LANCZOS,
            )
        board.paste(photo, (x + border, y + border))
    return _saved(board, output_dir)


def generate_stat_cards(
    stats: list[dict[str, Any]],
    design_token: dict[str, Any],
    output_dir: str,
) -> str:
    """Render two to four large-number cards into a PNG image."""
    from PIL import Image, ImageDraw

    if not 2 <= len(stats) <= 4:
        raise ValueError("Stat cards require between two and four statistics.")
    palette = palette_colors(design_token)
    canvas = Image.new("RGB", (1800, 900), palette["background"])
    draw = ImageDraw.Draw(canvas)
    detail_font = pil_font(25)
    margin, gap = 48, 28
    width = (1800 - margin * 2 - gap * (len(stats) - 1)) // len(stats)
    inner_width = width - 64
    design = design_token.get("design", design_token)
    radius = int(design.get("layout_rules", {}).get("corner_radius", 8))
    for index, stat in enumerate(stats):
        x = margin + index * (width + gap)
        draw.rounded_rectangle(
            (x, 50, x + width, 850),
            radius=radius,
            fill="#FFFFFF",
            outline=palette["accent"],
            width=3,
        )
        value = clean(str(stat.get("value", "")))[:40]
        label = clean(str(stat.get("label", "")))[:80]
        detail = clean(str(stat.get("detail", "")))[:240]
        value_font = _fit_font(draw, value, inner_width, 112, 44)
        label_size = 34
        while label_size > 18:
            label_font = pil_font(label_size)
            longest = max(label.split(), key=len, default="")
            if (
                _text_width(draw, longest, label_font) <= inner_width
                and len(_wrap_text(draw, label, label_font, inner_width)) <= 2
            ):
                break
            label_size -= 2
        label_font = pil_font(label_size)
        label_lines = _truncate(
            _wrap_text(draw, label, label_font, inner_width), 2
        )
        draw.text(
            (x + 30, 240), value, font=value_font, fill=palette["primary"]
        )
        for line_index, line in enumerate(label_lines):
            draw.text(
                (x + 32, 424 + line_index * (label_font.size + 6)),
                line,
                font=label_font,
                fill=palette["text"],
            )
        for line_index, line in enumerate(
            _wrap_text(draw, detail, detail_font, inner_width)[:5]
        ):
            draw.text(
                (x + 32, 520 + line_index * 32),
                line,
                font=detail_font,
                fill=palette["muted"],
            )
    return _saved(canvas, output_dir)
