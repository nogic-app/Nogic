"""Structured memo sections and plant tables for ReportLab exports."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib.enums import TA_LEFT
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, Spacer, Table, TableStyle

from memo_content import (
    EMPTY_SECTION,
    legal_constraint_items,
    memo_sections,
    plant_table_items,
    site_context,
    source_items,
    split_site_notes,
)
from memo_pdf_blocks import (
    ACCENT_SUBTLE,
    RULE,
    legal_reference_rows,
    legal_table,
    recommendation_block,
)
from memo_pdf_components import CheckboxParagraph
from memo_templates import MEMO_TEMPLATES, get_template_type

ParagraphFactory = Callable[..., Paragraph]


def append_sources(
    story: list[Any],
    messages: list[dict[str, Any]],
    styles: dict[str, Any],
    paragraph: ParagraphFactory,
) -> None:
    sources = source_items(messages)
    if not sources:
        return
    story.extend([
        PageBreak(),
        paragraph("Sources", styles["title"]),
        paragraph(
            "Every source cited in this chat, in order of first use.",
            styles["meta"],
        ),
    ])
    for index, (label, details) in enumerate(sources, start=1):
        story.append(paragraph(f"[{index}] {escape(label)}", styles["source_lead"]))
        detail = details[0] if details else "Source details unavailable."
        story.append(paragraph(escape(detail), styles["source_detail"]))


def append_plant_table(
    story: list[Any],
    messages: list[dict[str, Any]],
    styles: dict[str, Any],
    paragraph: ParagraphFactory,
) -> None:
    rows = [[
        paragraph(label, styles["table_header"])
        for label in ("Latin name", "Common name", "Water", "Sun", "Source")
    ]]
    for plant in plant_table_items(messages):
        rows.append([paragraph(value, styles["table"]) for value in plant])
    if len(rows) == 1:
        story.append(paragraph(EMPTY_SECTION, styles["empty"]))
        return
    table = Table(
        rows,
        colWidths=(44 * mm, 31 * mm, 21 * mm, 21 * mm, 41 * mm),
        repeatRows=1,
        hAlign="LEFT",
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT_SUBTLE),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, RULE),
        ("LINEBELOW", (0, 1), (-1, -1), 0.35, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(table)


def append_memo_sections(
    story: list[Any],
    messages: list[dict[str, Any]],
    styles: dict[str, Any],
    paragraph: ParagraphFactory,
    clean_markdown: Callable[[str], str],
    fix_arabic: Callable[[str], str],
    site_map_path: str | None = None,
    template_type: str = "default",
    headings: tuple[str, ...] | None = None,
) -> None:
    """Render the requested memo headings with template-specific treatment."""
    template_type = get_template_type(template_type)
    template = MEMO_TEMPLATES[template_type]
    section_items = dict(memo_sections(messages))
    order = template.section_order if headings is None else headings
    for heading in order:
        items = section_items.get(heading)
        if items is None:
            continue
        if heading != "Site Context" or template_type != "default":
            story.append(paragraph(heading, styles["section"]))
        if heading == "Legal Constraints":
            legal_items = legal_constraint_items(messages)
            if not legal_items:
                story.append(paragraph(EMPTY_SECTION, styles["empty"]))
                continue
            if template.visual == "legal":
                legal_reference_rows(
                    story, legal_items, styles, paragraph, fix_arabic
                )
                continue
            if template.checklist:
                checklist_style = styles["legal"].clone(
                    "ChecklistLegal", spaceAfter=5
                )
                for number, (law, jurisdiction) in enumerate(legal_items, start=1):
                    story.append(
                        CheckboxParagraph(
                            f"{number}. {escape(law)} — {escape(jurisdiction)}",
                            checklist_style,
                        )
                    )
                continue
            story.append(legal_table(legal_items, styles, paragraph, fix_arabic))
        elif heading == "Recommendations":
            if not items:
                story.append(paragraph(EMPTY_SECTION, styles["empty"]))
                continue
            recommendation_block(
                story,
                items,
                styles,
                paragraph,
                clean_markdown,
                boxed=template.visual == "client",
            )
        elif heading == "Checklist":
            if not items:
                story.append(paragraph(EMPTY_SECTION, styles["empty"]))
                continue
            step_style = styles["lead"].clone("ChecklistStep", spaceAfter=6)
            for number, lines in enumerate(items, start=1):
                story.append(
                    CheckboxParagraph(f"{number}. {escape(lines[0])}", step_style)
                )
        elif heading == "Plant Palette":
            append_plant_table(story, messages, styles, paragraph)
        elif heading == "Site Context" and items:
            site = site_context(messages)
            if not site:
                continue
            story.append(
                paragraph(
                    f"<b>Site Memo: {escape(site['name'])}</b>",
                    styles["lead"],
                )
            )
            if site_map_path:
                from reportlab.platypus import Image

                if template.visual == "site":
                    story.append(Image(site_map_path, width=166 * mm, height=95 * mm))
                else:
                    story.append(Image(site_map_path, width=500, height=220))
            if site["coords"]:
                lat, lon = site["coords"].split(", ", 1)
                story.append(
                    paragraph(
                        f"Coordinates: {escape(site['coords'])}",
                        styles["detail"],
                    )
                )
                link = (
                    "https://www.openstreetmap.org/"
                    f"?mlat={lat}&mlon={lon}#map=13/{lat}/{lon}"
                )
                story.append(
                    paragraph(
                        f'<link href="{escape(link)}" color="#4A6B4E">'
                        "Open in OpenStreetMap</link>",
                        styles["detail"],
                    )
                )
            for label, value in site["notes"].items():
                for index, note in enumerate(split_site_notes(value)):
                    prefix = f"<b>{escape(label)}:</b> " if index == 0 else ""
                    story.append(
                        paragraph(
                            f"&bull; {prefix}{clean_markdown(note)}",
                            styles["detail"],
                            alignment=TA_LEFT,
                        )
                    )
            story.append(
                paragraph(
                    "Map data © OpenStreetMap contributors",
                    styles["caption"],
                    alignment=TA_LEFT,
                )
            )
        elif not items:
            story.append(paragraph(EMPTY_SECTION, styles["empty"]))
        else:
            for lines in items:
                for index, line in enumerate(lines):
                    style = styles["lead"] if index == 0 else styles["detail"]
                    story.append(paragraph(clean_markdown(line), style))
                story.append(Spacer(1, 6))
