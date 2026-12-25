"""Chart, collage, and stat-card rendering for presentations.

The Matplotlib pipeline is the primary tier. When it fails, a pre-rendered
template PNG for the same chart type is used instead — the branded variant
first, then the neutral one — so the slide still carries a real visual. Both
tiers failing leaves the caller to collapse the visual slot.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

from chart_generator import (
    generate_chart,
    generate_mood_board,
    generate_plant_card,
    generate_stat_cards,
)
from markdown_clean import clean
from pptx_primitives import palette, place_image, rgb
from pptx_visuals import release_visual_slot

PLANT_CARD_ASPECT = 1200 / 800
MOOD_BOARD_ASPECT = 1600 / 1200

CHART_TEMPLATE_DIR = (
    Path(sys._MEIPASS) / "assets" / "chart_templates"
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent / "assets" / "chart_templates"
)

# The template set ships bar/line/pie/scatter art; an area chart reuses line.
CHART_TEMPLATE_ALIASES = {"area": "line"}

CHART_TIMING = {"seconds": 0.0}


def reset_chart_timing() -> None:
    CHART_TIMING["seconds"] = 0.0


def chart_seconds() -> float:
    return CHART_TIMING["seconds"]


def chart_template_path(chart_type: Any) -> str | None:
    """Return the tier-2 template PNG for a chart type: brand, then neutral."""
    if not isinstance(chart_type, str) or not chart_type.strip():
        return None
    name = chart_type.strip().casefold()
    name = CHART_TEMPLATE_ALIASES.get(name, name)
    for variant in ("brand", "neutral"):
        candidate = CHART_TEMPLATE_DIR / f"{name}_{variant}.png"
        if candidate.is_file():
            return str(candidate)
    return None


def _timed(render: Any, *args: Any) -> str:
    started = time.monotonic()
    try:
        return render(*args)
    finally:
        CHART_TIMING["seconds"] += time.monotonic() - started


def _fit_box(
    box: tuple[float, float, float, float], aspect: float
) -> tuple[float, float, float, float]:
    """Center an image of ``aspect`` inside ``box`` without stretching it."""
    left, top, width, height = box
    if width / height > aspect:
        fitted_width = height * aspect
        return (left + (width - fitted_width) / 2, top, fitted_width, height)
    fitted_height = width / aspect
    return (left, top + (height - fitted_height) / 2, width, fitted_height)


def _plant_cells(
    count: int, box: tuple[float, float, float, float]
) -> list[tuple[float, float, float, float]]:
    """Two-up cells for two cards, 2x2 cells for three or four cards."""
    columns = 2
    rows = 1 if count <= 2 else 2
    gap = 0.18
    left, top, width, height = box
    cell_width = (width - gap * (columns - 1)) / columns
    cell_height = (height - gap * (rows - 1)) / rows
    return [
        (
            left + (index % columns) * (cell_width + gap),
            top + (index // columns) * (cell_height + gap),
            cell_width,
            cell_height,
        )
        for index in range(count)
    ]


def render_chart_image(
    slide: Any,
    block_name: str,
    spec: Any,
    box: tuple[float, float, float, float],
    token: dict[str, Any],
    output_dir: str,
    show_title: bool = True,
) -> bool:
    """Draw the chart with Matplotlib, else the branded template PNG.

    Returns False when neither tier can produce a picture. A slide with no
    chart specification never receives a template graphic: showing art for
    data that does not exist would break Nogic's honesty contract.

    ``show_title=False`` skips the in-chart title when the slide heading
    already states the chart's subject, avoiding a duplicated label.
    """
    chart_type = spec.get("type") if isinstance(spec, dict) else None
    if not isinstance(spec, dict):
        print(
            "[PPTX] Slide has no chart specification; using text instead.",
            file=sys.stderr,
        )
        return False
    chart_spec = spec if show_title else {**spec, "title": ""}
    try:
        path = _timed(generate_chart, chart_spec, token, output_dir)
        place_image(slide, path, box)
    except Exception as error:  # noqa: BLE001 - the template tier takes over
        print(
            f"[PPTX] Chart rendering failed ({type(error).__name__}): {error}",
            file=sys.stderr,
        )
        template = chart_template_path(chart_type)
        if template is None:
            print(
                f"[PPTX] No template fallback for chart: {chart_type!r}",
                file=sys.stderr,
            )
            return False
        print(
            f"[PPTX] Using template fallback for chart: {chart_type}",
            file=sys.stderr,
        )
        try:
            place_image(slide, template, box)
        except OSError as template_error:
            print(
                f"[PPTX] Template fallback failed ({template_error}); "
                "collapsing visual slot.",
                file=sys.stderr,
            )
            return False
        _overlay_chart_title(slide, spec, box, token)
    release_visual_slot(slide, block_name)
    return True


def _overlay_chart_title(
    slide: Any,
    spec: Any,
    box: tuple[float, float, float, float],
    token: dict[str, Any],
) -> None:
    """Replace the template's "Data visualization" label with the real title."""
    title = str(spec.get("title") or "").strip() if isinstance(spec, dict) else ""
    title = clean(title)
    if not title:
        return
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Inches, Pt

    left, top, width, _ = box
    colors = palette(token)
    shape = slide.shapes.add_textbox(
        Inches(left + 0.18),
        Inches(top + 0.10),
        Inches(max(width - 0.36, 1.0)),
        Inches(0.48),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(colors["background"])
    shape.line.fill.background()
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(0.04)
    frame.margin_right = Inches(0.04)
    frame.text = title
    paragraph = frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.CENTER
    for run in paragraph.runs:
        run.font.size = Pt(14)
        run.font.bold = True
        run.font.color.rgb = rgb(colors["primary"])


def render_mood_board_image(
    slide: Any,
    block_name: str,
    images: list[str],
    box: tuple[float, float, float, float],
    token: dict[str, Any],
    output_dir: str,
) -> bool:
    """Render an image collage, returning False when the assets are unusable."""
    if not images:
        return False
    try:
        path = _timed(generate_mood_board, images, token, output_dir)
        place_image(slide, path, _fit_box(box, MOOD_BOARD_ASPECT))
    except Exception as error:  # noqa: BLE001 - the caller collapses the slot
        print(
            f"[PPTX] Mood board rendering failed ({type(error).__name__}): {error}",
            file=sys.stderr,
        )
        return False
    release_visual_slot(slide, block_name)
    return True


def render_plant_card_grid_image(
    slide: Any,
    block_name: str,
    plants: list[dict[str, Any]],
    box: tuple[float, float, float, float],
    token: dict[str, Any],
    output_dir: str,
) -> bool:
    """Render two to four Pillow plant cards as a slide grid.

    Every card is generated first, so a single failure returns False before any
    picture is placed and the caller can draw a clean text layout instead.
    """
    if not 2 <= len(plants) <= 4:
        return False
    try:
        paths = [
            _timed(generate_plant_card, plant, token, output_dir)
            for plant in plants
        ]
    except Exception as error:  # noqa: BLE001 - the caller collapses the slot
        print(
            f"[PPTX] Plant card rendering failed ({type(error).__name__}): {error}",
            file=sys.stderr,
        )
        return False
    try:
        for path, cell in zip(paths, _plant_cells(len(paths), box)):
            place_image(slide, path, _fit_box(cell, PLANT_CARD_ASPECT))
    except OSError as error:
        print(
            f"[PPTX] Plant card placement failed ({error}); "
            "collapsing visual slot.",
            file=sys.stderr,
        )
        return False
    release_visual_slot(slide, block_name)
    return True


def render_stat_cards_image(
    slide: Any,
    block_name: str,
    stats: list[dict[str, Any]],
    box: tuple[float, float, float, float],
    token: dict[str, Any],
    output_dir: str,
) -> bool:
    """Render large-number cards, returning False so the caller draws text."""
    if not 2 <= len(stats) <= 4:
        return False
    try:
        path = _timed(generate_stat_cards, stats, token, output_dir)
        place_image(slide, path, box)
    except Exception as error:  # noqa: BLE001 - the caller draws text instead
        print(
            f"[PPTX] Stat card rendering failed ({type(error).__name__}): {error}",
            file=sys.stderr,
        )
        return False
    release_visual_slot(slide, block_name)
    return True
