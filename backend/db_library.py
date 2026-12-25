"""Law, plant, and saved prompt library persistence."""

import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any

from db import COUNTRY_HASH_MIGRATION_KEY, get_connection
from runtime_paths import DATA_DIR


def migrate_library(conn):
    law_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(law_articles)")
    }
    if law_columns and not {"sub_law", "country"}.issubset(law_columns):
        legacy_sub_law = "sub_law" if "sub_law" in law_columns else "NULL"
        legacy_country = "country" if "country" in law_columns else "'MA'"
        conn.execute("ALTER TABLE law_articles RENAME TO law_articles_legacy")
        conn.execute(
            """
            CREATE VIRTUAL TABLE law_articles USING fts5(
                law_name,
                article_num,
                content,
                page_num UNINDEXED,
                sub_law UNINDEXED,
                country UNINDEXED,
                tokenize='unicode61 remove_diacritics 2'
            )
            """
        )
        conn.execute(
            "INSERT INTO law_articles "
            "(law_name, article_num, content, page_num, sub_law, country) "
            "SELECT law_name, article_num, content, page_num, "
            f"{legacy_sub_law}, {legacy_country} "
            "FROM law_articles_legacy"
        )
        conn.execute("DROP TABLE law_articles_legacy")

    hash_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(law_article_hashes)")
    }
    if "country" not in hash_columns:
        conn.execute(
            "ALTER TABLE law_article_hashes "
            "ADD COLUMN country TEXT NOT NULL DEFAULT 'MA'"
        )
    conn.execute(
        "UPDATE law_articles SET country = 'MA' WHERE country IS NULL OR country = ''"
    )
    hash_migration = conn.execute(
        "SELECT 1 FROM settings WHERE key = ?",
        (COUNTRY_HASH_MIGRATION_KEY,),
    ).fetchone()
    if not hash_migration:
        law_rows = conn.execute(
            "SELECT law_name, article_num, content, page_num, country FROM law_articles"
        ).fetchall()
        conn.execute("DELETE FROM law_article_hashes")
        for law_row in law_rows:
            country = law_row["country"] or "MA"
            conn.execute(
                "INSERT OR IGNORE INTO law_article_hashes "
                "(content_hash, law_name, article_num, page_num, country) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    law_article_hash(law_row["content"], country),
                    law_row["law_name"],
                    law_row["article_num"],
                    law_row["page_num"],
                    country,
                ),
            )
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, 'done') "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (COUNTRY_HASH_MIGRATION_KEY,),
        )


def law_article_hash(content: str, country: str) -> str:
    normalized = " ".join(content.split())
    return hashlib.sha256(f"{country}\0{normalized}".encode()).hexdigest()


def count_law_articles():
    with get_connection() as conn:
        row = conn.execute(
            "SELECT count(*) AS article_count, count(DISTINCT law_name) AS law_count "
            "FROM law_articles"
        ).fetchone()
    return {"article_count": row["article_count"], "law_count": row["law_count"]}


def rebuild_law_index() -> dict[str, int | bool]:
    with get_connection() as conn:
        hash_rows = conn.execute(
            "SELECT content_hash, law_name, article_num, page_num, country "
            "FROM law_article_hashes"
        ).fetchall()
        article_count = conn.execute("SELECT count(*) FROM law_articles").fetchone()[0]
        if article_count:
            conn.execute("INSERT INTO law_articles(law_articles) VALUES ('rebuild')")

    rebuilt_from_pdfs = article_count == 0
    if rebuilt_from_pdfs:
        from law_ingest import ingest_law_pdfs

        ingested_articles = ingest_law_pdfs()
        if hash_rows and ingested_articles == 0:
            raise RuntimeError(
                "Law hashes exist, but no source PDFs were found in "
                f"{DATA_DIR / 'laws'}. Restore the PDFs before rebuilding."
            )

    status = count_law_articles()
    if rebuilt_from_pdfs and hash_rows and status["article_count"] == 0:
        raise RuntimeError("The source PDFs did not produce any indexed articles.")
    return {
        "article_count": status["article_count"],
        "law_count": status["law_count"],
        "rebuilt_from_pdfs": rebuilt_from_pdfs,
        "success": True,
    }


def get_laws_metadata() -> list[dict[str, str | int]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT law_name AS name, country, count(*) AS article_count "
            "FROM law_articles "
            "GROUP BY law_name, country "
            "ORDER BY law_name COLLATE NOCASE, country"
        ).fetchall()
    return [dict(row) for row in rows]


def delete_law(law_name: str, country: str | None) -> None:
    from law_ingest import law_filename_from_name, normalize_country_code

    if not isinstance(law_name, str) or not law_name.strip():
        raise ValueError("The law name is required.")
    country_code = normalize_country_code(country)
    filename = law_filename_from_name(law_name.strip(), country_code)
    law_directory = DATA_DIR / "laws"
    stem = Path(filename).stem
    filenames = {
        f"{stem}{suffix}{language}.pdf"
        for suffix in ("", "-", "_")
        for language in ("fr", "ar")
    }
    filenames.add(filename)
    if country_code == "MA":
        legacy_stem = stem.replace("Law_MA_", "Law_", 1)
        filenames.update(
            f"{legacy_stem}{suffix}{language}.pdf"
            for suffix in ("", "-", "_")
            for language in ("fr", "ar")
        )
        filenames.add(f"{legacy_stem}.pdf")

    with get_connection() as conn:
        conn.execute(
            "DELETE FROM law_articles WHERE law_name = ? AND country = ?",
            (law_name.strip(), country_code),
        )
        conn.execute(
            "DELETE FROM law_article_hashes WHERE law_name = ? AND country = ?",
            (law_name.strip(), country_code),
        )
        for candidate in filenames:
            (law_directory / candidate).unlink(missing_ok=True)


def get_plants_metadata() -> list[dict[str, Any]]:
    from plant_search import load_plants

    return load_plants()


def delete_plant(plant_id: str) -> None:
    if not isinstance(plant_id, str) or not plant_id.strip():
        raise ValueError("The plant ID is required.")
    plant_id = plant_id.strip()

    from import_plants import save_plants
    from plant_search import load_plants

    plants = load_plants()
    remaining = [plant for plant in plants if plant["id"] != plant_id]
    if len(remaining) == len(plants):
        raise ValueError(f"No plant found with ID {plant_id}.")
    save_plants(remaining)


def delete_all_prompts() -> dict[str, object]:
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM prompt_library")
    return {"success": True, "deleted_count": cursor.rowcount}


def save_prompt(prompt_id: str, title: str, content: str) -> dict[str, object]:
    if not isinstance(prompt_id, str) or not prompt_id.strip():
        raise ValueError("The prompt ID must be a non-empty string.")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("The prompt title must be a non-empty string.")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("The prompt content must be a non-empty string.")

    with get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO prompt_library (id, title, content, created_at) "
            "VALUES (?, ?, ?, ?)",
            (prompt_id.strip(), title.strip(), content, datetime.now().isoformat()),
        )
    return {"success": True, "id": prompt_id.strip()}


def get_prompts() -> list[dict[str, object]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, title, content, created_at, auto_saved, usage_count "
            "FROM prompt_library "
            "ORDER BY created_at DESC"
        ).fetchall()
    return [
        {
            "id": row["id"],
            "title": row["title"],
            "content": row["content"],
            "created_at": row["created_at"],
            "auto_saved": bool(row["auto_saved"]),
            "usage_count": int(row["usage_count"]),
        }
        for row in rows
    ]


def delete_prompt(prompt_id: str) -> dict[str, object]:
    if not isinstance(prompt_id, str) or not prompt_id.strip():
        raise ValueError("The prompt ID must be a non-empty string.")
    with get_connection() as conn:
        conn.execute("DELETE FROM prompt_library WHERE id = ?", (prompt_id.strip(),))
    return {"success": True, "id": prompt_id.strip()}
