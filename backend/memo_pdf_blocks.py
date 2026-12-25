"""Template-specific memo blocks for the PDF renderer.

The recommendation rows and legal citation panels are large enough to live in
their own module so the memo section renderer stays readable.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

RULE = colors.HexColor("#E5E3DD")
ACCENT_SUBTLE = colors.HexColor("#E8EDE7")
FOREST = colors.HexColor("#3F5E45")
_ARABIC_CHARACTERS = (
    r"\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff"
)
_ARABIC_RUN = re.compile(
    rf"[{_ARABIC_CHARACTERS}]+(?:\s+[{_ARABIC_CHARACTERS}]+)*"
)
ParagraphFactory = Callable[..., Paragraph]


def legal_paragraph(
    text: str,
    style: Any,
    fix_arabic: Callable[[str], str],
) -> Paragraph:
    """Render one citation with Arabic runs shaped and the rest escaped."""
    parts: list[str] = []
    start = 0
    for match in _ARABIC_RUN.finditer(text):
        parts.append(escape(text[start:match.start()]))
        parts.append(escape(fix_arabic(match.group())))
        start = match.end()
    parts.append(escape(text[start:]))
    return Paragraph(
        "".join(parts),
        style.clone("LegalConstraintLeft", alignment=TA_LEFT),
    )


def legal_table(
    legal_items: list[tuple[str, str]],
    styles: dict[str, Any],
    paragraph: ParagraphFactory,
    fix_arabic: Callable[[str], str],
) -> Table:
    """Return the default two-column citation table."""
    rows = [
        [
            legal_paragraph(law, styles["legal"], fix_arabic),
            paragraph(jurisdiction, styles["legal"]),
        ]
        for law, jurisdiction in legal_items
    ]
    table = Table(rows, colWidths=(124 * mm, 42 * mm), hAlign="LEFT")
    table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.35, RULE),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return table


def recommendation_block(
    story: list[Any],
    items: list[list[str]],
    styles: dict[str, Any],
    paragraph: ParagraphFactory,
    clean_markdown: Callable[[str], str],
    boxed: bool,
) -> None:
    """Render recommendation lines as numbered rows, optionally on Sage."""
    for number, lines in enumerate(items, start=1):
        text = f"<b>{number:02d}</b>&#160;&#160;{clean_markdown(lines[0])}"
        if not boxed:
            story.append(paragraph(text, styles["lead"]))
            story.append(Spacer(1, 4))
            continue
        row = Table([[paragraph(text, styles["lead"])]], colWidths=(166 * mm,))
        row.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), ACCENT_SUBTLE),
            ("LINEBEFORE", (0, 0), (0, 0), 3, FOREST),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        story.append(row)
        story.append(Spacer(1, 5))


def legal_reference_rows(
    story: list[Any],
    legal_items: list[tuple[str, str]],
    styles: dict[str, Any],
    paragraph: ParagraphFactory,
    fix_arabic: Callable[[str], str],
) -> None:
    """Render each citation as a bordered article panel."""
    for number, (law, jurisdiction) in enumerate(legal_items, start=1):
        panel = Table(
            [[[
                paragraph(f"<b>Article {number}</b>", styles["meta"]),
                legal_paragraph(law, styles["legal"], fix_arabic),
                paragraph(jurisdiction, styles["meta"]),
            ]]],
            colWidths=(166 * mm,),
        )
        panel.setStyle(TableStyle([
            ("LINEBEFORE", (0, 0), (0, 0), 4, FOREST),
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.append(panel)
        story.append(Spacer(1, 8))
