"""Inspect generated documents and score file-generation evals."""

from pathlib import Path
from typing import Any
from zipfile import BadZipFile

from pptx_scoring import inspect_pptx


def _pdf_has_chart(path: Path) -> bool:
    """Detect an embedded chart image in a generated PDF.

    ReportLab charts are embedded as raster images, so a page with at least
    one image carries a chart. Vector drawings are also accepted because some
    generators draw the chart directly.
    """
    import pdfplumber

    with pdfplumber.open(str(path)) as document:
        return any(page.images for page in document.pages)


def _inspect_document(path: Path, file_format: str) -> tuple[int, str, bool]:
    if file_format == "pdf":
        from pypdf import PdfReader

        document = PdfReader(str(path))
        return (
            len(document.pages),
            "\n".join(page.extract_text() or "" for page in document.pages),
            _pdf_has_chart(path),
        )
    if file_format == "docx":
        from docx import Document

        document = Document(str(path))
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        headings = sum(
            paragraph.style.name.casefold().startswith("heading")
            for paragraph in document.paragraphs
        )
        table_text = [
            cell.text
            for table in document.tables
            for row in table.rows
            for cell in row.cells
        ]
        return headings, "\n".join(paragraphs + table_text), False
    if file_format == "xlsx":
        from openpyxl import load_workbook

        workbook = load_workbook(path, read_only=False, data_only=True)
        try:
            text = "\n".join(
                str(cell.value)
                for sheet in workbook.worksheets
                for row in sheet.iter_rows()
                for cell in row
                if cell.value is not None
            )
            has_chart = any(sheet._charts for sheet in workbook.worksheets)
            return len(workbook.worksheets), text, has_chart
        finally:
            workbook.close()
    raise ValueError(f"Unsupported generated document format: {file_format}")


def score_file(expected: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    raw_path = payload.get("file_path") or payload.get("generated_file_path")
    reasons: list[str] = []
    score = 0.0
    path = Path(str(raw_path)) if raw_path else None
    if path is None or not path.is_file():
        return {"pass": False, "score": 0.0, "reason": "Generated file does not exist"}
    score += 0.3
    if path.stat().st_size > 20 * 1024:
        score += 0.2
    else:
        reasons.append("Generated file is not larger than 20 KB")

    file_format = str(expected.get("format", "")).casefold().lstrip(".")
    extracted_text = ""
    criteria_passed = True
    try:
        if file_format == "pptx":
            slides, extracted_text, has_chart, has_image, has_plant_card = inspect_pptx(
                path
            )
            structure_count = slides
            if expected.get("must_have_chart") and not has_chart:
                criteria_passed = False
                reasons.append("No native chart or PNG chart image found")
            if expected.get("must_have_images") and not has_image:
                criteria_passed = False
                reasons.append("No image shapes found")
            if expected.get("must_have_plant_cards") and not has_plant_card:
                criteria_passed = False
                reasons.append("No image slide with plant-related text found")
        else:
            if path.suffix.casefold() != f".{file_format}":
                reasons.append(
                    f"Expected a .{file_format} file, found "
                    f"{path.suffix or 'no extension'}"
                )
                criteria_passed = False
                structure_count = 0
                has_chart = False
            else:
                structure_count, extracted_text, has_chart = _inspect_document(
                    path, file_format
                )
                score += 0.1
            if expected.get("must_have_chart") and not has_chart:
                criteria_passed = False
                reasons.append("No spreadsheet chart found")

        minimum = int(
            expected.get(
                "min_slides",
                expected.get(
                    "min_pages",
                    expected.get("min_sections", expected.get("min_sheets", 0)),
                ),
            )
        )
        if structure_count >= minimum:
            score += 0.2
        else:
            criteria_passed = False
            reasons.append(
                f"Expected at least {minimum} content units, found {structure_count}"
            )
    except (
        BadZipFile,
        ImportError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
    ) as error:
        return {
            "pass": False,
            "score": round(score, 3),
            "reason": f"Could not inspect generated file: {error}",
        }

    required_text = expected.get("must_contain_text", [])
    lowered_text = extracted_text.casefold()
    missing = [value for value in required_text if value.casefold() not in lowered_text]
    if not missing:
        score += 0.2
    else:
        criteria_passed = False
        reasons.append(f"Missing required document text: {', '.join(missing)}")
    threshold = float(payload.get("pass_threshold", 0.9))
    return {
        "pass": round(score, 10) >= threshold and criteria_passed,
        "score": round(score, 3),
        "reason": "; ".join(reasons) if reasons else "All checks passed.",
    }
