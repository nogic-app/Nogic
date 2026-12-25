"""Per-template cover pages and header treatments for PDF exports.

Each named memo template gets its own cover block so a reader can tell the
five documents apart at a glance: the traditional memo opens on a cover page,
the client summary on a sage banner, the legal reference behind a heavy
citation rule, the checklist under a tick-box rule, and the site analysis
under a site masthead.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, Spacer, Table, TableStyle

from memo_templates import MEMO_TEMPLATES, get_template_type

INK = colors.HexColor("#1F1F1D")
SECONDARY = colors.HexColor("#6B6B66")
FOREST = colors.HexColor("#3F5E45")
SAGE = colors.HexColor("#DDE6D8")
RULE = colors.HexColor("#D9D5C3")
CONTENT_WIDTH = 166 * mm
ParagraphFactory = Callable[..., Paragraph]

EYEBROWS = {
    "memo": "CHAT EXPORT",
    "client": "CLIENT SUMMARY",
    "legal": "LEGAL REFERENCE",
    "checklist": "CHECKLIST",
    "site": "SITE ANALYSIS",
}

SUBLINES = {
    "client": "Recommendations first · plain language · plants and site at a glance",
    "legal": "Cited articles only · no plant or site content",
    "checklist": "Tick each step as it is completed · minimal prose",
    "site": "Map · Coordinates · Site intelligence · Planting",
}


def _band(
    height: float,
    color: Any,
    width: float = CONTENT_WIDTH,
) -> Table:
    """Return a full-width colour band used as a visual divider."""
    band = Table([[""]], colWidths=(width,), rowHeights=(height,))
    band.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), color),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return band


def _identity(
    story: list[Any],
    styles: dict[str, Any],
    paragraph: ParagraphFactory,
    user_name: str,
    current_date: str,
    message_count: int | None,
    model_name: str | None,
) -> None:
    """Append the shared Prepared by / Date / message-count metadata."""
    story.append(
        paragraph(
            f"Prepared by: {user_name or 'Not specified'}",
            styles["meta"],
        )
    )
    story.append(paragraph(f"Date: {current_date}", styles["meta"]))
    if message_count is not None:
        story.append(
            paragraph(
                f"{message_count} messages · Model {model_name or 'Not specified'}",
                styles["meta"],
            )
        )


def append_cover(
    story: list[Any],
    template_type: str,
    title: str,
    styles: dict[str, Any],
    paragraph: ParagraphFactory,
    *,
    user_name: str,
    current_date: str,
    message_count: int | None = None,
    model_name: str | None = None,
    heading: str = "Nogic Report",
) -> None:
    """Append the template's cover treatment to a ReportLab story."""
    template_type = get_template_type(template_type)
    template = MEMO_TEMPLATES[template_type]
    eyebrow_style = styles["meta"].clone("Eyebrow")
    eyebrow_style.fontName = "Helvetica-Bold"
    eyebrow_style.fontSize = 9
    eyebrow_style.leading = 12
    eyebrow_style.textColor = FOREST
    subline_style = styles["meta"].clone("Subline")
    subline_style.textColor = SECONDARY

    if template.visual == "memo":
        header = Table(
            [[
                paragraph("Nogic", styles["wordmark"]),
                paragraph("Chat export", styles["meta"]),
            ]],
            colWidths=(83 * mm, 83 * mm),
        )
        header.setStyle(TableStyle([
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(header)
        story.append(_band(1.4, FOREST))
        story.append(Spacer(1, 22))
        story.append(paragraph(EYEBROWS["memo"], eyebrow_style))
        story.append(Spacer(1, 6))
        story.append(paragraph(heading, styles["title"]))
        story.append(Spacer(1, 18))
        _identity(
            story, styles, paragraph, user_name, current_date,
            message_count, model_name,
        )
        if template.cover_page:
            story.append(PageBreak())
        return

    if template.visual == "client":
        banner = Table(
            [[[
                paragraph(EYEBROWS["client"], eyebrow_style),
                Spacer(1, 6),
                paragraph(heading, styles["title"]),
            ]]],
            colWidths=(CONTENT_WIDTH,),
        )
        banner.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), SAGE),
            ("BOX", (0, 0), (-1, -1), 0, SAGE),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, -1), 14),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
        ]))
        story.append(banner)
        story.append(Spacer(1, 8))
        if SUBLINES["client"]:
            story.append(paragraph(SUBLINES["client"], subline_style))
        story.append(Spacer(1, 6))
        _identity(
            story, styles, paragraph, user_name, current_date,
            message_count, model_name,
        )
        return

    if template.visual == "legal":
        panel = Table(
            [[[
                paragraph(EYEBROWS["legal"], eyebrow_style),
                Spacer(1, 4),
                paragraph(heading, styles["title"]),
                Spacer(1, 4),
                paragraph(SUBLINES["legal"], subline_style),
            ]]],
            colWidths=(CONTENT_WIDTH,),
        )
        panel.setStyle(TableStyle([
            ("LINEBEFORE", (0, 0), (0, 0), 5, FOREST),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.append(panel)
        story.append(Spacer(1, 8))
        _identity(
            story, styles, paragraph, user_name, current_date,
            message_count, model_name,
        )
        return

    if template.visual == "checklist":
        story.append(paragraph(EYEBROWS["checklist"], eyebrow_style))
        story.append(_band(1.0, RULE))
        story.append(Spacer(1, 10))
        story.append(paragraph(heading, styles["title"]))
        story.append(paragraph(SUBLINES["checklist"], subline_style))
        story.append(Spacer(1, 6))
        _identity(
            story, styles, paragraph, user_name, current_date,
            message_count, model_name,
        )
        return

    # site analysis
    story.append(paragraph(EYEBROWS["site"], eyebrow_style))
    story.append(Spacer(1, 4))
    story.append(paragraph(heading, styles["title"]))
    story.append(paragraph(SUBLINES["site"], subline_style))
    story.append(Spacer(1, 8))
    story.append(_band(2.2, SAGE))
    story.append(Spacer(1, 8))
    _identity(
        story, styles, paragraph, user_name, current_date,
        message_count, model_name,
    )
