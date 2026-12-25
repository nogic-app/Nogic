"""One-time backfill that tags pre-existing law articles with their sub-law."""

import os
import sys

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from db import get_connection
from law_naming import LAWS_DIRECTORY, law_filename_from_name
from pdf_extraction import detect_recueil_sections

SUB_LAW_MIGRATION_KEY = "law_sub_law_backfill_v1"


def _pending_recueil_names() -> dict[str, str]:
    """Map expected filenames to law names whose articles lack a sub-law."""
    with get_connection() as connection:
        pending = [
            row["law_name"]
            for row in connection.execute(
                "SELECT DISTINCT law_name FROM law_articles "
                "WHERE sub_law IS NULL"
            )
        ]
    names: dict[str, str] = {}
    for law_name in pending:
        try:
            current_filename = law_filename_from_name(law_name)
            names[current_filename] = law_name
            names[current_filename.replace("Law_MA_", "Law_", 1)] = law_name
        except ValueError:
            continue
    return names


def backfill_recueil_sub_laws() -> int:
    """Tag articles indexed before the ``sub_law`` column existed.

    This runs once per installation. New uploads are tagged during
    ingestion, and a missing source PDF simply leaves the old rows untouched.
    """
    with get_connection() as connection:
        already_done = connection.execute(
            "SELECT 1 FROM settings WHERE key = ?",
            (SUB_LAW_MIGRATION_KEY,),
        ).fetchone()
    if already_done:
        return 0

    pending = _pending_recueil_names()
    updates: list[tuple[str, str, int, int]] = []
    if pending and os.path.isdir(LAWS_DIRECTORY):
        for filename in sorted(os.listdir(LAWS_DIRECTORY)):
            law_name = pending.get(filename)
            if not law_name or not filename.lower().endswith(".pdf"):
                continue
            pdf_path = os.path.join(LAWS_DIRECTORY, filename)
            try:
                with open(pdf_path, "rb") as source:
                    document = PdfReader(source)
                    sections = detect_recueil_sections(document)
            except (OSError, PdfReadError) as error:
                print(
                    f"Warning: could not inspect {filename} for recueil sections: "
                    f"{error}",
                    file=sys.stderr,
                )
                continue
            for index, (start_page, title) in enumerate(sections):
                end_page = (
                    sections[index + 1][0]
                    if index + 1 < len(sections)
                    else 10**9
                )
                updates.append((title, law_name, start_page, end_page))

    tagged = 0
    with get_connection() as connection:
        for title, law_name, start_page, end_page in updates:
            cursor = connection.execute(
                "UPDATE law_articles SET sub_law = ? "
                "WHERE law_name = ? AND page_num >= ? AND page_num < ? "
                "AND sub_law IS NULL",
                (title, law_name, start_page, end_page),
            )
            tagged += cursor.rowcount
        connection.execute(
            "INSERT INTO settings (key, value) VALUES (?, 'done') "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (SUB_LAW_MIGRATION_KEY,),
        )
    if tagged:
        print(f"Tagged {tagged} recueil articles by contained law.", file=sys.stderr)
    return tagged
