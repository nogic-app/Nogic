"""PDF text extraction and OCR fallback helpers."""

import logging
import os
import re
import sys
import unicodedata
from collections.abc import Callable, Iterator, Sequence
from contextlib import ExitStack
from typing import Protocol

import pdfplumber
import pytesseract
from PIL import Image
from pypdf import PdfReader
from pypdf.generic import Destination

TESSERACT_DLL_ERROR_MESSAGE = (
    "Tesseract is missing required Windows DLLs (Visual C++ Redistributable). "
    "Please install the Visual C++ Redistributable from Microsoft."
)
logger = logging.getLogger(__name__)


class TesseractDependencyError(RuntimeError):
    pass


class _TextPage(Protocol):
    def extract_text(self) -> str | None: ...


class _PageImage(Protocol):
    original: Image.Image


class _RenderablePage(Protocol):
    def to_image(self, *, resolution: int) -> _PageImage: ...


class _RenderedDocument(Protocol):
    pages: Sequence[_RenderablePage]


MOJIBAKE_PATTERN = re.compile(
    r"(?:Ã[\x80-\xBF]|Â[\x80-\xBF]|â(?:€|€™|€œ|€¦)|ï¿½|"
    r"[ÐÑØÙ][\x80-\xBF])"
)
MISSING_YEAR_PAREN = re.compile(
    r"(?<=[a-zàâçéèêëîïôûùüÿœæ])((?:19|20)\d{2})\)",
    re.IGNORECASE,
)


def _garbage_ratio(text: str) -> float:
    visible_characters = sum(not character.isspace() for character in text)
    if visible_characters == 0:
        return 0.0

    suspicious_characters = sum(
        not character.isspace()
        and unicodedata.category(character) in {"Cc", "Cf", "Cs", "Co", "Cn"}
        for character in text
    )
    suspicious_characters += text.count("\ufffd")
    suspicious_characters += sum(
        len(match.group(0)) for match in MOJIBAKE_PATTERN.finditer(text)
    )
    return suspicious_characters / visible_characters


def _extract_page_text(
    page: _TextPage,
    page_number: int,
    filepath: str,
    render_page: Callable[[], Image.Image],
) -> str | None:
    page_text = page.extract_text() or ""
    if page_text.strip() and _garbage_ratio(page_text) <= 0.30:
        return page_text

    from system_actions import get_tesseract_path

    tesseract_path = get_tesseract_path()
    if tesseract_path is None:
        print(
            f"Tesseract is not installed. OCR skipped for page {page_number}.",
            file=sys.stderr,
        )
        return None

    image = render_page().convert("RGB")
    tess_root = os.path.join(
        os.environ.get("APPDATA", ""),
        "com.nogic.app",
        "requirements",
        "tesseract",
    )
    tess_exe = os.path.join(tess_root, "tesseract.exe")
    tess_data = os.path.join(tess_root, "tessdata")

    logger.info(
        "OCR Setup -> EXE: %s (exists: %s)",
        tess_exe,
        os.path.exists(tess_exe),
    )
    logger.info(
        "OCR Setup -> TESSDATA: %s (exists: %s)",
        tess_data,
        os.path.exists(tess_data),
    )

    if os.path.exists(tess_exe):
        pytesseract.pytesseract.tesseract_cmd = tess_exe
        os.environ["TESSDATA_PREFIX"] = tess_data
    elif tesseract_path != "system":
        pytesseract.pytesseract.tesseract_cmd = tesseract_path

    try:
        ocr_text = pytesseract.image_to_string(image, lang="fra+ara+eng")
    except Exception as error:
        logger.exception("Tesseract failed to run.")
        error_text = str(error).casefold()
        if any(
            marker in error_text
            for marker in (
                "0xc0000135",
                "the specified module could not be found",
                "winerror 126",
                "vcruntime140.dll",
                "msvcp140.dll",
            )
        ):
            raise TesseractDependencyError(TESSERACT_DLL_ERROR_MESSAGE) from error
        raise

    if ocr_text.strip() and _garbage_ratio(ocr_text) <= 0.30:
        return ocr_text

    print(
        f"Warning: Skipping page {page_number} of {filepath}; "
        "OCR did not produce usable text.",
        file=sys.stderr,
    )
    return None


def _clean_section_title(title: str) -> str:
    cleaned = " ".join(title.split())
    return MISSING_YEAR_PAREN.sub(r" (\1)", cleaned)


def _outline_entries(
    reader: PdfReader,
    outline: Sequence[object],
    level: int = 1,
) -> Iterator[tuple[int, str, int]]:
    for item in outline:
        if isinstance(item, list):
            yield from _outline_entries(reader, item, level + 1)
            continue
        if not isinstance(item, Destination):
            continue
        page_index = reader.get_destination_page_number(item)
        if page_index >= 0:
            yield level, str(item.title), page_index + 1


def detect_recueil_sections(document: PdfReader) -> list[tuple[int, str]]:
    """Return ``(start_page, document_title)`` entries from a recueil outline."""
    toc = list(_outline_entries(document, document.outline))
    if not toc:
        return []

    metadata = document.metadata
    descriptor = " ".join(
        str(value or "")
        for value in (
            metadata.title if metadata else "",
            metadata.subject if metadata else "",
        )
    ).casefold()
    volet_count = sum(
        1
        for level, title, _ in toc
        if level == 1 and title.strip().casefold().startswith("volet ")
    )
    cover_text = ""
    if "recueil" not in descriptor and volet_count < 2:
        cover_text = " ".join(
            document.pages[index].extract_text() or ""
            for index in range(min(4, len(document.pages)))
        ).casefold()
    if "recueil" not in descriptor and volet_count < 2 and "recueil" not in cover_text:
        return []

    sections: list[tuple[int, str]] = []
    seen_pages: set[int] = set()
    for level, title, page in toc:
        if level != 2 or page < 1:
            continue
        cleaned = _clean_section_title(title)
        if not cleaned or page in seen_pages:
            continue
        seen_pages.add(page)
        sections.append((page, cleaned))

    sections.sort(key=lambda section: section[0])
    return sections if len(sections) >= 2 else []


def extract_law_pdf(
    filepath: str,
    source_path: str,
) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """Extract quality-gated page text, rendering pages only for OCR fallback."""
    page_chunks: list[tuple[int, str]] = []
    with ExitStack() as stack:
        stream = stack.enter_context(open(filepath, "rb"))
        document = PdfReader(stream)
        sections = detect_recueil_sections(document)
        render_document: _RenderedDocument | None = None

        def render_page(page_index: int) -> Image.Image:
            nonlocal render_document
            if render_document is None:
                render_document = stack.enter_context(pdfplumber.open(filepath))
            return render_document.pages[page_index].to_image(
                resolution=200
            ).original

        for page_index in range(len(document.pages)):
            page_number = page_index + 1
            page_text = _extract_page_text(
                document.pages[page_index],
                page_number,
                source_path,
                lambda index=page_index: render_page(index),
            )
            if page_text and page_text.strip():
                page_chunks.append((page_number, page_text.strip()))

    return sections, page_chunks


def warn_if_tesseract_missing() -> None:
    from system_actions import get_tesseract_path

    if get_tesseract_path() is None:
        print(
            "Warning: Tesseract was not found. "
            "OCR will be skipped for scanned pages.",
            file=sys.stderr,
        )
