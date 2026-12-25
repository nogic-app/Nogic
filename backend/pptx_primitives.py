"""Low-level python-pptx drawing primitives for the presentation renderer."""

from __future__ import annotations

import html
import os
import re
from typing import Any

from markdown_clean import clean_blocks, inline_spans

# Slide fields that carry a visual or a title, never body copy.
NON_TEXT_KEYS = {
    "block",
    "heading",
    "chart_spec",
    "images",
    "image",
    "image_query",
    "image_path",
    "image_attribution",
    "image_credit",
    "image_credits",
    "map",
    "plants",
}


def palette(token: dict[str, Any]) -> dict[str, str]:
    """Resolve the five presentation colors from a design token profile."""
    design = token.get("design", token)
    colors = design.get("colors", design) if isinstance(design, dict) else {}
    return {
        key: str(colors.get(key, default))
        for key, default in {
            "primary": "#3F5E45",
            "accent": "#DDE6D8",
            "background": "#F6F4EC",
            "text": "#1E2327",
            "muted": "#4F5A54",
        }.items()
    }


def rgb(value: str) -> Any:
    """Convert a ``#RRGGBB`` string into a python-pptx color."""
    from pptx.dml.color import RGBColor

    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        raise ValueError(f"Invalid presentation color: {value!r}")
    return RGBColor.from_string(value[1:])


def font_name(token: dict[str, Any]) -> str:
    """Return the design token's heading font when it is installed."""
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import font_manager

    design = token.get("design", token)
    typography = design.get("typography", {}) if isinstance(design, dict) else {}
    requested = typography.get("heading_font", "Instrument Sans")
    try:
        font_manager.findfont(requested, fallback_to_default=False)
        return requested
    except (ValueError, TypeError):
        return "Calibri"


def strings(value: Any) -> list[str]:
    """Coerce a slide field into a clean list of strings."""
    if not isinstance(value, list):
        return []
    return [
        item if isinstance(item, str) else str(item)
        for item in value
        if isinstance(item, (str, int, float))
    ]


def _item_line(value: Any) -> str:
    """One readable line for a structured list item (e.g. a step or card)."""
    if isinstance(value, dict):
        return " — ".join(
            str(inner)
            for key, inner in value.items()
            if key not in NON_TEXT_KEYS and isinstance(inner, (str, int, float))
        )
    return str(value)


def slide_text_lines(item: dict[str, Any]) -> list[str]:
    """Readable text lines from any slide fields that are not a visual."""
    lines: list[str] = []
    for key, value in item.items():
        if key in NON_TEXT_KEYS or value is None:
            continue
        if isinstance(value, list):
            lines.extend(
                f"• {_item_line(line)}"
                for line in value
                if isinstance(line, (str, int, float, dict))
            )
        elif isinstance(value, (str, int, float)):
            lines.append(f"{key.replace('_', ' ').title()}: {value}")
    return lines


def local_asset(value: Any) -> str | None:
    """Return a usable local file path, rejecting URLs and missing files."""
    if not isinstance(value, str) or not value.strip():
        return None
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", value):
        return None
    try:
        return value if os.path.isfile(value) else None
    except OSError:
        return None


def add_text(
    slide: Any,
    text: str,
    box: tuple[float, float, float, float],
    size: int,
    color: str,
    font: str,
    bold: bool = False,
    align: Any = None,
    track: bool = False,
    italic: bool = False,
) -> Any:
    """Add a wrapped text box and return the created shape.

    ``track`` registers the box as a neighbour of the current visual slot so a
    failed asset can expand it into the freed space.
    """
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Inches, Pt

    if align is None:
        align = PP_ALIGN.LEFT
    left, top, width, height = box
    shape = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(0.08)
    frame.margin_right = Inches(0.08)
    frame.margin_top = Inches(0.04)
    frame.margin_bottom = Inches(0.04)
    # Models emit block Markdown (headings, bullets, tables, rules); normalize
    # it before python-pptx splits the text into paragraphs. Inline emphasis
    # stays for the span loop below so bold/italic/links become real runs.
    text = html.unescape(str(text))
    text = clean_blocks(re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE))
    text = re.sub(r"<[^>]+>", "", text)
    frame.text = text
    for paragraph in frame.paragraphs:
        paragraph.alignment = align
        raw = paragraph.text
        if not raw:
            continue
        paragraph.clear()
        for span in inline_spans(raw):
            if not span.text:
                continue
            run = paragraph.add_run()
            run.text = span.text
            run.font.name = "Consolas" if span.code else font
            run.font.size = Pt(size)
            run.font.bold = bold or span.bold
            run.font.italic = italic or span.italic
            run.font.color.rgb = rgb(color)
            if span.href:
                run.hyperlink.address = span.href
    if track:
        from pptx_visuals import track_text

        track_text(slide, shape)
    return shape


def add_panel(
    slide: Any,
    box: tuple[float, float, float, float],
    color: str,
    token: dict[str, Any],
) -> Any:
    """Add a rounded, borderless color panel."""
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Inches

    left, top, width, height = box
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    shape.line.fill.background()
    design = token.get("design", token)
    radius = design.get("layout_rules", {}).get("corner_radius", 8)
    shape.adjustments[0] = min(0.5, max(0.0, float(radius) / 100))
    return shape


def place_image(
    slide: Any,
    path: str,
    box: tuple[float, float, float, float],
) -> None:
    """Place a picture at an absolute slide box, raising when it is missing."""
    from pptx.util import Inches

    left, top, width, height = box
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Presentation image not found: {path}")
    slide.shapes.add_picture(
        path, Inches(left), Inches(top), Inches(width), Inches(height)
    )
