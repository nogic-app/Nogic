"""Renderers and format routing for generated documents."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from docx import Document
from docx.shared import Pt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from document_context import UNSPECIFIED, formatted_date
from excel_builder import build_workbook
from export_paths import FORMAT_LABELS, export_path
from markdown_clean import _markdown_lines, clean_markdown
from memo_docx_components import write_docx_spans
from memo_pdf_components import CheckboxParagraph
from memo_templates import MEMO_TEMPLATES, get_template_type
from memo_templates import format_template_markdown as _format_template_markdown
from template_registry import resolve_template_id
from worker_events import Emit

logger = logging.getLogger(__name__)
REPORT_TITLE = "Nogic Report"


def _unicode_font_name() -> str:
    """Return a bundled Unicode font so French accents and Arabic render.

    ReportLab's built-in Helvetica cannot display every accented glyph and
    is never embedded, which kept generated PDFs far below the expected
    size. Amiri is bundled with Nogic and is registered lazily.
    """
    if "Amiri" in pdfmetrics.getRegisteredFontNames():
        return "Amiri"
    font_path = Path(__file__).resolve().parent / "data" / "fonts" / "Amiri-Regular.ttf"
    if not font_path.is_file():
        return "Helvetica"
    pdfmetrics.registerFont(TTFont("Amiri", str(font_path)))
    pdfmetrics.registerFontFamily(
        "Amiri", normal="Amiri", bold="Amiri", italic="Amiri", boldItalic="Amiri"
    )
    return "Amiri"
SKILL_FORMATS = {"pdf": "PDF", "word": "Word", "excel": "Excel"}
PPTX_DEPENDENCY_ERROR = (
    "PPTX generation requires additional Python packages. "
    "Run: pip install python-pptx matplotlib seaborn Pillow"
)


def render_pptx_skill(
    query: str,
    chat_context: list[dict[str, Any]],
    content: dict[str, Any] | None = None,
    model: str | None = None,
    output_dir: str | None = None,
    rag_context: str | None = None,
    template_id: str | None = None,
    emit_event: Emit | None = None,
    req_id: Any = None,
    session_id: str | None = None,
    interactive: bool = False,
) -> dict[str, Any]:
    """Route PPTX generation through its optional-dependency boundary."""
    import sys

    try:
        from pptx_skill import generate_pptx_skill as implementation

        return implementation(
            query,
            chat_context,
            content=content,
            model=model,
            output_dir=output_dir,
            rag_context=rag_context,
            template_id=template_id,
            emit_event=emit_event,
            req_id=req_id,
            session_id=session_id,
            interactive=interactive,
        )
    except ImportError as error:
        print(f"[PPTX] Optional dependency missing: {error}", file=sys.stderr)
        return {"success": False, "error": PPTX_DEPENDENCY_ERROR}


def _explicit_memo_template(
    format: str,
    template_id: str | None,
) -> str | None:
    """Resolve an explicit registry template to a memo layout key.

    Returns None when the request should fall back to keyword auto-detection:
    an unknown ID, an empty value, or a registered template without a dedicated
    memo layout.
    """
    template = resolve_template_id(template_id, format)
    if template is None:
        return None
    try:
        return get_template_type(str(template["id"]))
    except ValueError:
        logger.warning(
            "[SKILL] %s template %s has no dedicated memo layout; "
            "using auto-detect.",
            format,
            template["id"],
        )
        return None


def _output_path(fmt: str, title: str) -> str:
    normalized_format = fmt
    suffix = (
        "docx" if normalized_format == "word" else "xlsx" if fmt == "excel" else fmt
    )
    directory = os.path.join(os.path.expanduser("~"), "Documents", "Nogic Exports")
    return export_path(FORMAT_LABELS[normalized_format], title, suffix, directory)


def _render_pdf(
    markdown: str,
    path: str,
    template_type: str,
    user_name: str = "",
    current_date: str = "",
) -> None:
    template = MEMO_TEMPLATES[template_type]
    from memo_pdf_charts import chart_for_markdown

    styles = getSampleStyleSheet()
    font_name = _unicode_font_name()
    body = ParagraphStyle(
        "SkillBody",
        parent=styles["BodyText"],
        fontName=font_name,
        fontSize=10.5 if template_type == "default" else template.body_size,
        leading=15 if template_type == "default" else template.body_size * 1.4,
        textColor=colors.HexColor("#2B2B28"),
        spaceAfter=8,
    )
    heading = ParagraphStyle(
        "SkillHeading",
        parent=body,
        fontName=font_name,
        fontSize=14 if template_type == "default" else template.section_size,
        leading=18 if template_type == "default" else template.section_size * 1.3,
        textColor=colors.HexColor("#1F1F1D"),
        spaceBefore=8,
    )
    title_style = ParagraphStyle(
        "SkillTitle",
        parent=styles["Title"],
        fontName=font_name,
        fontSize=template.title_size if template_type != "default" else 25,
        leading=(
            template.title_size + 5 if template_type != "default" else 30
        ),
    )
    metadata = ParagraphStyle(
        "SkillMetadata",
        parent=styles["BodyText"],
        fontName=font_name,
        fontSize=9,
        textColor=colors.HexColor("#6B6B66"),
        spaceAfter=4,
    )
    story: list[Any] = [Paragraph(REPORT_TITLE, title_style)]
    story.append(
        Paragraph(f"Prepared by: {escape(user_name or UNSPECIFIED)}", metadata)
    )
    story.append(
        Paragraph(f"Date: {escape(current_date or formatted_date())}", metadata)
    )
    story.append(Spacer(1, 8))
    chart = chart_for_markdown(markdown)
    if chart is not None:
        from PIL import Image as PILImage
        from reportlab.platypus import Image as ReportLabImage

        chart_path, chart_title = chart
        try:
            with PILImage.open(chart_path) as image:
                width, height = image.size
            draw_width = 160 * mm
            draw_height = draw_width * height / max(width, 1)
            if draw_height > 105 * mm:
                draw_height = 105 * mm
                draw_width = draw_height * width / max(height, 1)
            story.append(ReportLabImage(chart_path, width=draw_width, height=draw_height))
            story.append(
                Paragraph(
                    f"Figure 1 &mdash; {escape(chart_title)}",
                    metadata,
                )
            )
            story.append(Spacer(1, 8))
        except OSError:
            pass
    for line in clean_markdown(_format_template_markdown(
        markdown, template_type
    )).split("<br/>"):
        if not line.strip():
            story.append(Spacer(1, 5))
        elif line.startswith("<b>") and line.endswith("</b>"):
            story.append(Paragraph(line, heading))
        elif line.startswith(("\u2610 ", "\u2611 ")):
            story.append(
                CheckboxParagraph(
                    line[2:],
                    body,
                    checked=line.startswith("\u2611 "),
                )
            )
        else:
            story.append(Paragraph(line, body))
    document = SimpleDocTemplate(
        path,
        pagesize=A4,
        leftMargin=22 * mm,
        rightMargin=22 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=REPORT_TITLE,
    )
    document.build(story)


def _looks_like_heading(line: str) -> bool:
    """Heuristic: short, title-case lines without sentence-ending punctuation."""
    stripped = line.strip()
    if not stripped:
        return False
    if stripped.startswith(("\u2610 ", "\u2611 ", "\u2022 ", "- ", "* ")):
        return False
    if len(stripped) > 70:
        return False
    if stripped[-1] in {".", "!", "?", ":", ";", ","}:
        return False
    # Headings typically have at least one capital letter and aren't all lowercase.
    if stripped == stripped.lower():
        return False
    return True


def _render_word(
    markdown: str,
    path: str,
    template_type: str,
    user_name: str = "",
    current_date: str = "",
) -> None:
    template = MEMO_TEMPLATES[template_type]
    document = Document()
    document.core_properties.title = REPORT_TITLE
    title = document.add_heading(REPORT_TITLE, level=0)
    if template_type != "default":
        title.runs[0].font.size = Pt(template.title_size)
        document.styles["Normal"].font.size = Pt(template.body_size)
        document.styles["Heading 1"].font.size = Pt(template.section_size)
    document.add_paragraph(f"Prepared by: {user_name or UNSPECIFIED}")
    document.add_paragraph(f"Date: {current_date or formatted_date()}")
    cleaned = _format_template_markdown(markdown, template_type)
    for line, is_heading in _markdown_lines(cleaned):
        if not line.strip():
            document.add_paragraph()
            continue
        if is_heading or _looks_like_heading(line):
            p = document.add_heading(line, level=1)
            if template_type != "default":
                for run in p.runs:
                    run.font.size = Pt(template.section_size)
        elif line.startswith(("\u2610 ", "\u2611 ")):
            p = document.add_paragraph()
            write_docx_spans(p, line, template.body_size)
        else:
            p = document.add_paragraph()
            write_docx_spans(p, line, template.body_size)
    document.save(path)


def _render_excel(markdown: str, path: str, user_prompt: str = "") -> None:
    build_workbook(markdown, user_prompt, path)


def render_document(
    format: str,
    markdown: str,
    title: str,
    user_prompt: str,
    template_type: str,
    user_name: str,
    current_date: str,
) -> str:
    """Render Markdown to the requested document format and return its path."""
    filename_title = title.strip()
    if not filename_title or filename_title.casefold() in {"chat", "new chat", "report"}:
        filename_title = user_prompt
    path = _output_path(format, filename_title)
    if format == "pdf":
        _render_pdf(markdown, path, template_type, user_name, current_date)
    elif format == "word":
        _render_word(markdown, path, template_type, user_name, current_date)
    else:
        _render_excel(markdown, path, user_prompt)
    return path

