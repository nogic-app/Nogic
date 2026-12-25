"""Shared Pillow helpers for presentation assets (fonts, wrapping, colors).

Plant cards live in ``plant_cards``; mood boards and stat cards live in
``pillow_boards``. This module has no renderer of its own.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any

CARD_SIZE = (1200, 800)
CARD_RADIUS = 12
CARD_PANEL_RATIO = 0.40
CARD_CREAM = "#F7F5EF"
CARD_SHADOW = "#D9D5C3"


def palette_colors(token: dict[str, Any]) -> dict[str, str]:
    """Resolve the five presentation colors from a design token profile."""
    design = token.get("design", token)
    colors = design.get("colors", design) if isinstance(design, dict) else {}
    return {
        key: str(colors.get(key, fallback))
        for key, fallback in {
            "primary": "#3F5E45",
            "secondary": "#8B7355",
            "accent": "#DDE6D8",
            "background": "#F6F4EC",
            "text": "#1E2327",
            "muted": "#4F5A54",
        }.items()
    }


def _font_file(serif: bool = False) -> str:
    """Return an installed OFL font file, preferring Instrument Sans."""
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import font_manager

    families = ("DejaVu Serif",) if serif else ("Instrument Sans", "DejaVu Sans")
    for family in families:
        try:
            return font_manager.findfont(family, fallback_to_default=False)
        except ValueError:
            continue
    filename = "DejaVuSerif.ttf" if serif else "DejaVuSans.ttf"
    return os.path.join(matplotlib.get_data_path(), "fonts", "ttf", filename)


def pil_font(size: int, serif: bool = False) -> Any:
    """Load a Pillow font at the requested size."""
    from PIL import ImageFont

    return ImageFont.truetype(_font_file(serif), size=size)


def _text_width(draw: Any, text: str, font: Any) -> float:
    """Rendered width of a string for the given PIL font."""
    left, _, right, _ = draw.textbbox((0, 0), text, font=font)
    return right - left


def _fit_font(draw: Any, text: str, max_width: float, size: int, floor: int) -> Any:
    """Largest font at or below ``size`` that keeps ``text`` inside a card."""
    while size > floor:
        font = pil_font(size)
        if _text_width(draw, text, font) <= max_width:
            return font
        size -= 4
    return pil_font(floor)


def _wrap_text(draw: Any, text: str, font: Any, max_width: float) -> list[str]:
    """Greedy word wrap so card copy stays inside its column."""
    lines: list[str] = []
    current = ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if current and _text_width(draw, trial, font) > max_width:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def _truncate(lines: list[str], limit: int) -> list[str]:
    """Cap wrapped lines, marking the last visible line with an ellipsis."""
    if len(lines) <= limit:
        return lines
    kept = lines[:limit]
    kept[-1] = kept[-1].rstrip(" ,.;:") + "..."
    return kept


def _saved(image: Any, output_dir: str) -> str:
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    path = os.path.abspath(os.path.join(output_dir, f"{uuid.uuid4()}.png"))
    image.save(path, format="PNG")
    return path
