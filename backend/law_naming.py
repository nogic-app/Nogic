"""Law filenames, country codes, and article markers shared by the ingest paths."""

import os
import re
from datetime import datetime

from runtime_paths import DATA_DIR

LAWS_DIRECTORY = os.path.join(DATA_DIR, "laws")

ARTICLE_PATTERN = re.compile(
    r"^\s*(?:(?:Article|ART\.|Section|Sec\.|Titre|Chapitre)\s+|"
    r"(?:المادة|الفصل)\s*|§\s*|"
    r"(?=\d+\s*\r?\n\s*[\u0600-\u06FF])|"
    r"(?:Regulation|Directive)\s+)"
    r"(?P<number>premier|(?:\([A-Za-z0-9]+\)\s*)?\d+(?:[./]\d+)*"
    r"(?:er)?(?:\s*(?:bis|ter|quater))?|[IVXLCDM]+|[٠-٩۰-۹]+)"
    r"\b\s*[:.\-–—]?",
    re.IGNORECASE | re.MULTILINE,
)


def _article_number(raw_number: str) -> str:
    number = raw_number.strip().lower()
    return "1" if number == "premier" else number


def _normalize_law_name(name: str) -> str:
    """Strip an existing Loi prefix before adding the canonical prefix."""
    cleaned = re.sub(r"^\s*loi\s*", "", name, flags=re.IGNORECASE).strip()
    return f"Loi {cleaned}"


def _law_name_from_filename(filename: str) -> str:
    identifier = os.path.splitext(os.path.basename(filename))[0].removeprefix("Law_")
    identifier = re.sub(r"^(?:[A-Z]{2}|INT)_", "", identifier)
    language_match = re.fullmatch(r"(.+)_(fr|ar)", identifier, re.IGNORECASE)
    if language_match:
        identifier = language_match.group(1)
        if language_match.group(2).lower() == "ar":
            identifier = f"{identifier} (ar)"
    return _normalize_law_name(identifier)


def normalize_country_code(country: str | None) -> str:
    if country is not None and not isinstance(country, str):
        raise ValueError("The country code must be two letters or INT.")
    code = (country or "MA").strip().upper()
    if not code:
        return "MA"
    if not re.fullmatch(r"(?:[A-Z]{2}|INT)", code):
        raise ValueError("The country code must be two letters or INT.")
    return code


def law_filename_from_name(law_name: str, country: str = "MA") -> str:
    """Build a country-prefixed filename while preserving Unicode characters."""
    country_code = normalize_country_code(country)
    identifier = re.sub(
        r"^(?:(?:Law|Loi)[ _])+",
        "",
        law_name.strip(),
        flags=re.IGNORECASE,
    )
    identifier = _normalize_law_name(identifier)[len("Loi "):]
    sanitized = re.sub(r'[\\/:*?"<>|]', "", identifier).replace(" ", "_")
    if not sanitized:
        sanitized = f"Document_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    return f"Law_{country_code}_{sanitized}.pdf"


def _sub_law_for_page(
    page_number: int,
    sections: list[tuple[int, str]],
) -> str | None:
    sub_law = None
    for start_page, title in sections:
        if start_page > page_number:
            break
        sub_law = title
    return sub_law
