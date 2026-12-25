import hashlib
import os
import re
import sys

from db import get_connection, law_article_hash
from law_naming import (
    ARTICLE_PATTERN,
    LAWS_DIRECTORY,
    _article_number,
    _law_name_from_filename,
    _sub_law_for_page,
    law_filename_from_name,
    normalize_country_code,
)
from law_recueil import backfill_recueil_sub_laws
from pdf_extraction import (
    extract_law_pdf,
    warn_if_tesseract_missing,
)

# Re-exported for callers that import these from the ingest module.
__all__ = [
    "ARTICLE_PATTERN",
    "LAWS_DIRECTORY",
    "backfill_recueil_sub_laws",
    "ingest_law_pdfs",
    "ingest_pdf",
    "law_filename_from_name",
    "normalize_country_code",
]


def _is_toc_entry(content: str) -> bool:
    if not content:
        return True
    stripped = content.strip()
    if re.search(r"[.\u2026]{3,}\s*\d+\s*$", stripped):
        return True
    if len(stripped) < 50:
        return True

    lines = [line.strip() for line in content.splitlines() if line.strip()]
    if len(lines) < 3:
        return False
    structural = sum(
        bool(
            re.match(
                r"^(TITRE|CHAPITRE|SECTION|LIVRE|PARTIE)\b",
                line,
                re.IGNORECASE,
            )
        )
        for line in lines
    )
    return structural >= 2


def _content_hash(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text.lower().strip())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _detect_recueil(text: str) -> bool:
    premier_count = len(
        re.findall(r"(?i)(article\s+premier|article\s+1\b)", text)
    )
    return premier_count > 5


def ingest_pdf(filepath: str, law_name: str, country: str = "MA") -> int:
    country_code = normalize_country_code(country)
    pdf_path = filepath
    if not os.path.exists(pdf_path):
        script_relative_path = os.path.join(os.path.dirname(__file__), filepath)
        if os.path.exists(script_relative_path):
            pdf_path = script_relative_path

    sections, page_chunks = extract_law_pdf(pdf_path, filepath)
    full_text = "\n".join(page_text for _, page_text in page_chunks)
    if _detect_recueil(full_text):
        print(
            "[INGEST] Detected recueil (compilation) — multiple Article 1 found",
            file=sys.stderr,
        )

    article_rows: list[tuple[str, str, str, int, str | None, str]] = []
    recognized_markers = 0
    current_article: str | None = None
    current_page: int | None = None
    current_content = ""

    def save_current_article() -> None:
        if current_article is not None and current_page is not None:
            content = current_content.strip()
            if _is_toc_entry(content):
                print(
                    f"[INGEST] Skipping TOC entry: {content[:60]!r}",
                    file=sys.stderr,
                )
                return
            article_rows.append(
                (
                    law_name,
                    current_article,
                    content,
                    current_page,
                    _sub_law_for_page(current_page, sections),
                    country_code,
                )
            )

    for page_number, page_text in page_chunks:
        markers = list(ARTICLE_PATTERN.finditer(page_text))
        recognized_markers += len(markers)
        if not markers:
            if current_article is not None:
                current_content += "\n" + page_text
            continue

        if current_article is not None:
            current_content += "\n" + page_text[:markers[0].start()]

        for index, marker in enumerate(markers):
            save_current_article()
            current_article = _article_number(marker.group("number"))
            current_page = page_number
            end = (
                markers[index + 1].start()
                if index + 1 < len(markers)
                else len(page_text)
            )
            current_content = page_text[marker.start():end]

    save_current_article()

    if recognized_markers == 0:
        article_rows = [
            (
                law_name,
                f"Page {page_number}",
                page_text,
                page_number,
                _sub_law_for_page(page_number, sections),
                country_code,
            )
            for page_number, page_text in page_chunks
        ]
        if len(article_rows) > 20 and all(
            row[1].startswith("Page") for row in article_rows
        ):
            print(
                f"[INGEST] WARNING: {os.path.basename(filepath)} appears to be "
                "page-chunked. Arabic or non-standard article headings may not "
                "be detected. Consider using a French version or check that the "
                "PDF has selectable text.",
                file=sys.stderr,
            )

    with get_connection() as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS law_article_hashes ("
            "content_hash TEXT PRIMARY KEY, "
            "law_name TEXT NOT NULL, "
            "article_num TEXT NOT NULL, "
            "page_num INTEGER NOT NULL, "
            "country TEXT NOT NULL DEFAULT 'MA')"
        )
        connection.execute(
            "DELETE FROM law_articles WHERE law_name = ? AND country = ?",
            (law_name, country_code),
        )
        connection.execute(
            "DELETE FROM law_article_hashes WHERE law_name = ? AND country = ?",
            (law_name, country_code),
        )
        inserted = 0
        seen_hashes: set[str] = set()
        for row in article_rows:
            content_hash = _content_hash(row[2])
            if content_hash in seen_hashes:
                print(
                    "[INGEST] Skipping duplicate content hash",
                    file=sys.stderr,
                )
                continue
            seen_hashes.add(content_hash)
            article_hash = law_article_hash(row[2], row[5])
            marker = connection.execute(
                "INSERT OR IGNORE INTO law_article_hashes "
                "(content_hash, law_name, article_num, page_num, country) "
                "VALUES (?, ?, ?, ?, ?)",
                (article_hash, row[0], row[1], row[3], row[5]),
            )
            if marker.rowcount == 0:
                continue
            connection.execute(
                "INSERT INTO law_articles "
                "(law_name, article_num, content, page_num, sub_law, country) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                row,
            )
            inserted += 1

    skipped = len(article_rows) - inserted
    print(
        f"Indexed {inserted} articles for {law_name}"
        + (f" ({skipped} duplicates skipped)." if skipped else "."),
        file=sys.stderr,
    )
    if sections:
        print(
            f"Detected a recueil with {len(sections)} contained documents.",
            file=sys.stderr,
        )
    return inserted


def ingest_law_pdfs() -> int:
    if not os.path.isdir(LAWS_DIRECTORY):
        return 0

    total_articles = 0
    for pdf_path in sorted(
        os.path.join(LAWS_DIRECTORY, filename)
        for filename in os.listdir(LAWS_DIRECTORY)
        if filename.lower().endswith(".pdf")
    ):
        filename = os.path.basename(pdf_path)
        match = re.match(r"Law_([A-Z]{2}|INT)_", filename)
        country = match.group(1) if match else "MA"
        total_articles += ingest_pdf(
            pdf_path,
            _law_name_from_filename(pdf_path),
            country,
        )
    return total_articles


if __name__ == "__main__":
    from db import init_db

    warn_if_tesseract_missing()
    init_db()
    ingest_law_pdfs()
