"""End-to-end checks for document identity headers and the Markdown cleaner.

Run from the repository root:

    python scripts/test_templates.py

The test writes one PDF, one Word document, and one PPTX into a temporary
directory, then reads each file back and asserts that the cover carries the
user name and export date and that no Markdown marker leaked into the text.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from ai_skills import generate_document
from document_context import UNSPECIFIED, document_identity
from docx import Document
from markdown_clean import clean, clean_markdown, markdown_spans
from memo_layout_docx import render_docx
from memo_layout_pdf import render_pdf
from memo_templates import MEMO_TEMPLATES
from PIL import Image
from pptx import Presentation
from pptx_skill import generate_pptx_skill
from pypdf import PdfReader
from template_fixtures import memo_messages, pptx_slides

USER_NAME = "Amina Test"
SAMPLE_MARKDOWN = (
    "## Summary\n\n"
    "**Bold text**, *italic text*, `code span`, and "
    "[a link](https://example.com).\n\n"
    "- First bullet\n"
    "- Second bullet\n\n"
    "1. First step\n"
    "2. Second step\n\n"
    "| Plant | Water |\n"
    "| --- | --- |\n"
    "| Olea europaea | Low |\n\n"
    "---\n\n"
    "Final paragraph with ***both styles***."
)


def _remembered_date() -> str:
    return datetime.now().strftime("%B %d, %Y").replace(" 0", " ")


def _pdf_text(path: str) -> str:
    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def _word_text(path: str) -> str:
    document = Document(path)
    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def _pptx_text(path: str) -> str:
    parts: list[str] = []
    for slide in Presentation(path).slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text_frame.text)
    return "\n".join(parts)


NAMED_MEMOS = (
    ("pdf_default_memo", "default"),
    ("pdf_client_summary", "client_summary"),
    ("pdf_legal_reference", "legal_reference"),
    ("pdf_checklist", "checklist"),
    ("pdf_site_analysis_report", "site_analysis"),
)
NAMED_PPTX = (
    ("pptx_default_deck", "Create a default deck"),
    ("pptx_client_pitch", "Create a client pitch"),
    ("pptx_site_analysis_deck", "Create a site analysis deck"),
    ("pptx_plant_palette", "Create a plant palette deck"),
    ("pptx_maintenance_plan", "Create a maintenance plan deck"),
)


def _size_report(label: str, paths: list[Path]) -> None:
    """Print rendered sizes and flag any two files that came out identical."""
    print(f"\n{label} template sizes:")
    by_size: dict[int, list[str]] = {}
    for path in paths:
        size = os.path.getsize(path)
        by_size.setdefault(size, []).append(path.name)
        print(f"  {path.name:32} {size:>9,} bytes")
    duplicates = [names for names in by_size.values() if len(names) > 1]
    if duplicates:
        print(f"  IDENTICAL SIZES: {duplicates}")
    else:
        print("  All sizes differ.")


class NamedTemplateSizeTests(unittest.TestCase):
    """Render the 15 named templates and prove their output is not identical."""

    def setUp(self) -> None:
        self.output_dir = Path(tempfile.gettempdir()) / "nogic-template-tests"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.asset = self.output_dir / "map-fixture.png"
        if not self.asset.exists():
            Image.new("RGB", (320, 200), "#DDE6D8").save(self.asset)

    def _memos(self, suffix: str) -> list[Path]:
        paths: list[Path] = []
        renderer = render_pdf if suffix == "pdf" else render_docx
        for template_id, template_type in NAMED_MEMOS:
            if suffix == "docx":
                template_id = template_id.replace("pdf_", "docx_", 1)
            path = self.output_dir / f"{template_id}.{suffix}"
            renderer(
                "Rabat setback and planting memo",
                memo_messages(),
                str(path),
                "test-model",
                "Amina Test",
                None,
                template_type,
            )
            paths.append(path)
        return paths

    def _decks(self) -> list[Path]:
        paths: list[Path] = []
        raw_dir = self.output_dir / "_raw"
        raw_dir.mkdir(exist_ok=True)
        with patch(
            "db.get_settings",
            return_value={"activeModel": "", "userName": "Amina Test"},
        ):
            for template_id, query in NAMED_PPTX:
                result = generate_pptx_skill(
                    query,
                    [],
                    content={"slides": pptx_slides(template_id, str(self.asset))},
                    output_dir=str(raw_dir),
                    rag_context="",
                )
                raw = Path(result["file_path"])
                named = self.output_dir / f"{template_id}.pptx"
                named.write_bytes(raw.read_bytes())
                raw.unlink()
                paths.append(named)
        return paths

    def test_named_templates_render_with_distinct_file_sizes(self):
        for label, suffix in (("PDF", "pdf"), ("Word", "docx")):
            paths = self._memos(suffix)
            _size_report(label, paths)
            sizes = [os.path.getsize(path) for path in paths]
            self.assertEqual(len(set(sizes)), len(sizes), f"{label} outputs collide")

        paths = self._decks()
        _size_report("PPTX", paths)
        sizes = [os.path.getsize(path) for path in paths]
        self.assertEqual(len(set(sizes)), len(sizes), "PPTX outputs collide")


class DocumentIdentityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.output_dir = Path(self.temporary_directory.name)
        self.date = _remembered_date()

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _assert_identity(self, text: str, label: str) -> None:
        self.assertIn(f"Prepared by: {USER_NAME}", text, label)
        self.assertIn(f"Date: {self.date}", text, label)

    def _assert_no_markdown(self, text: str, label: str) -> None:
        for marker in ("**", "`", "---"):
            self.assertNotIn(marker, text, f"{label} leaked {marker!r}")
        self.assertNotIn("*", text, f"{label} leaked an asterisk")

    def _render_document(self, output_format: str, template_type: str) -> str:
        suffix = "pdf" if output_format == "pdf" else "docx"
        path = str(self.output_dir / f"{template_type}.{suffix}")
        with (
            patch(
                "ai_skills.get_settings",
                return_value={"userName": USER_NAME},
            ),
            patch(
                "ai_skills.ollama.chat",
                return_value={
                    "message": {"content": SAMPLE_MARKDOWN},
                },
            ),
            patch("skill_renderers._output_path", return_value=path),
        ):
            generate_document(
                output_format,
                "Write a short site report",
                [],
                "test-model",
                template_type=template_type,
            )
        return path

    def test_pdf_templates_carry_name_date_and_clean_markdown(self):
        for template_type in MEMO_TEMPLATES:
            with self.subTest(template=template_type):
                text = _pdf_text(self._render_document("pdf", template_type))
                self._assert_identity(text, f"PDF {template_type}")
                self._assert_no_markdown(text, f"PDF {template_type}")
                self.assertIn("Bold text", text)

    def test_word_templates_carry_name_date_and_clean_markdown(self):
        for template_type in MEMO_TEMPLATES:
            with self.subTest(template=template_type):
                text = _word_text(self._render_document("word", template_type))
                self._assert_identity(text, f"Word {template_type}")
                self._assert_no_markdown(text, f"Word {template_type}")
                self.assertIn("Bold text", text)

    def test_pptx_title_slide_carries_name_date_and_clean_markdown(self):
        content = {
            "slides": [
                {
                    "block": "title",
                    "heading": "Design Concept",
                    "subheading": "A calmer site",
                },
                {
                    "block": "two_column_text",
                    "heading": "Markdown Check",
                    "left_heading": "Left",
                    "left_body": "**Bold**, *italic*, `code`, and "
                    "[a link](https://example.com)",
                    "right_heading": "Right",
                    "right_body": "- First bullet\n- Second bullet\n\n"
                    "| Plant | Water |\n| --- | --- |\n"
                    "| Olea europaea | Low |\n\n---",
                },
                {
                    "block": "credits_sources",
                    "heading": "Credits",
                    "credits": ["Test source"],
                },
            ]
        }
        with patch(
            "db.get_settings",
            return_value={"activeModel": "test-model", "userName": USER_NAME},
        ):
            result = generate_pptx_skill(
                "design concept deck",
                [],
                content=content,
                output_dir=str(self.output_dir),
            )
        text = _pptx_text(result["file_path"])
        self._assert_identity(text, "PPTX")
        self._assert_no_markdown(text, "PPTX")
        self.assertIn("Bold", text)
        self.assertIn("Olea europaea", text)

    def test_blank_user_name_falls_back_to_not_specified(self):
        self.assertEqual(document_identity({})["user_name"], UNSPECIFIED)

    def test_cleaner_leaves_no_literal_markers(self):
        self.assertEqual(
            clean("**Bold**, *italic*, `code`, and --- rule"),
            "Bold, italic, code, and rule",
        )
        self.assertNotIn("<b>", clean("**Bold** and *italic*"))
        self.assertIn("<b>", clean_markdown("**Bold** and *italic*"))
        spans = markdown_spans("A [link](https://example.com) and `code`")
        self.assertTrue(any(span.href == "https://example.com" for span in spans))
        self.assertTrue(any(span.code for span in spans))


if __name__ == "__main__":
    unittest.main(verbosity=2)
