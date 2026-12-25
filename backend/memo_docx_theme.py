"""Per-template cover treatments for Word memo exports.

The five named templates open differently on purpose: a memo cover, a Sage
client banner, a ruled legal masthead, a tick-box checklist header, and a site
analysis masthead with a Sage rule.
"""

from __future__ import annotations

from typing import Any

from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from memo_docx_components import (
    _remove_table_borders,
    add_bottom_border,
    align_for_text,
    docx_run,
    shade_cell,
)
from memo_templates import MEMO_TEMPLATES, get_template_type

INK = RGBColor(0x1F, 0x1F, 0x1D)
RULE = "D9D5C3"
SAGE = "DDE6D8"

EYEBROWS = {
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


def add_left_border(paragraph: Any, color: str, size: int = 24) -> None:
    """Draw a heavy left rule on a Word paragraph (legal masthead)."""
    properties = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), str(size))
    left.set(qn("w:space"), "8")
    left.set(qn("w:color"), color)
    borders.append(left)
    properties.append(borders)


def _tinted_row(document: Any, fill: str, paragraphs: int = 2) -> Any:
    """Return one shaded, borderless full-width cell for a banner."""
    table = document.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.columns[0].width = Inches(6.3)
    cell = table.rows[0].cells[0]
    cell.width = Inches(6.3)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    shade_cell(cell, fill)
    _remove_table_borders(table)
    first = cell.paragraphs[0]
    for _ in range(paragraphs - 1):
        cell.add_paragraph()
    return cell, first


def add_identity(
    document: Any,
    user_name: str,
    current_date: str,
    message_count: int | None,
    model_name: str | None,
    secondary: Any,
    size: float = 9.5,
) -> None:
    """Append the shared Prepared by / Date / message-count metadata."""
    prepared = document.add_paragraph()
    prepared.paragraph_format.space_after = Pt(2)
    docx_run(prepared, f"Prepared by: {user_name or 'Not specified'}", size, secondary)
    date_paragraph = document.add_paragraph()
    date_paragraph.paragraph_format.space_after = Pt(2)
    docx_run(date_paragraph, f"Date: {current_date}", size, secondary)
    if message_count is None:
        return
    summary = document.add_paragraph()
    summary.paragraph_format.space_after = Pt(12)
    text = f"{message_count} messages · Model {model_name or 'Not specified'}"
    align_for_text(summary, text)
    docx_run(summary, text, size, secondary)
    add_bottom_border(summary, RULE)


def add_cover(
    document: Any,
    template_type: str,
    heading: str,
    accent: Any,
    secondary: Any,
    *,
    user_name: str,
    current_date: str,
    message_count: int | None = None,
    model_name: str | None = None,
    title_size: float = 25,
) -> None:
    """Append the template-specific Word cover block."""
    template_type = get_template_type(template_type)
    template = MEMO_TEMPLATES[template_type]

    if template.visual == "memo":
        header = document.add_table(rows=1, cols=2)
        header.alignment = WD_TABLE_ALIGNMENT.CENTER
        header.autofit = False
        header.columns[0].width = Inches(3.2)
        header.columns[1].width = Inches(3.2)
        left, right = header.rows[0].cells
        left.width = Inches(3.2)
        right.width = Inches(3.2)
        docx_run(left.paragraphs[0], "Nogic", 16, accent, True)
        docx_run(right.paragraphs[0], "Chat export", 9.5, secondary)
        right.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _remove_table_borders(header)

        title = document.add_paragraph()
        title.paragraph_format.space_before = Pt(8)
        title.paragraph_format.space_after = Pt(4)
        align_for_text(title, heading)
        docx_run(title, heading, title_size, INK, True)
        add_identity(
            document, user_name, current_date, message_count, model_name, secondary
        )
        if template.cover_page:
            document.add_page_break()
        return

    if template.visual == "client":
        cell, eyebrow = _tinted_row(document, SAGE, paragraphs=3)
        docx_run(eyebrow, EYEBROWS["client"], 9, accent, True)
        title = cell.paragraphs[1]
        title.paragraph_format.space_before = Pt(4)
        docx_run(title, heading, title_size, accent, True)
        subline = cell.paragraphs[2]
        subline.paragraph_format.space_before = Pt(4)
        docx_run(subline, SUBLINES["client"], 9, secondary)
        document.add_paragraph().paragraph_format.space_after = Pt(2)
        add_identity(
            document, user_name, current_date, message_count, model_name, secondary
        )
        return

    if template.visual == "legal":
        eyebrow = document.add_paragraph()
        eyebrow.paragraph_format.space_after = Pt(2)
        add_left_border(eyebrow, "3F5E45", 30)
        docx_run(eyebrow, EYEBROWS["legal"], 9, accent, True)
        title = document.add_paragraph()
        add_left_border(title, "3F5E45", 30)
        docx_run(title, heading, title_size, accent, True)
        subline = document.add_paragraph()
        subline.paragraph_format.space_after = Pt(10)
        add_left_border(subline, "3F5E45", 30)
        docx_run(subline, SUBLINES["legal"], 9, secondary)
        add_identity(
            document, user_name, current_date, message_count, model_name, secondary
        )
        return

    if template.visual == "checklist":
        eyebrow = document.add_paragraph()
        eyebrow.paragraph_format.space_after = Pt(2)
        docx_run(eyebrow, EYEBROWS["checklist"], 9, accent, True)
        title = document.add_paragraph()
        title.paragraph_format.space_after = Pt(2)
        docx_run(title, heading, title_size, accent, True)
        add_bottom_border(title, RULE)
        subline = document.add_paragraph()
        subline.paragraph_format.space_after = Pt(8)
        docx_run(subline, SUBLINES["checklist"], 9, secondary)
        add_identity(
            document, user_name, current_date, message_count, model_name, secondary
        )
        return

    # site analysis
    cell, eyebrow = _tinted_row(document, SAGE, paragraphs=3)
    docx_run(eyebrow, EYEBROWS["site"], 9, accent, True)
    title = cell.paragraphs[1]
    title.paragraph_format.space_before = Pt(4)
    docx_run(title, heading, title_size, accent, True)
    subline = cell.paragraphs[2]
    subline.paragraph_format.space_before = Pt(4)
    docx_run(subline, SUBLINES["site"], 9, secondary)
    document.add_paragraph().paragraph_format.space_after = Pt(2)
    add_identity(
        document, user_name, current_date, message_count, model_name, secondary
    )
