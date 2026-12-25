"""Settings, settings migrations, and SQLite backup operations."""

import os
import shutil
import sqlite3
import tempfile
from pathlib import Path
from uuid import uuid4

import db
from db import SMART_FEATURES_MIGRATION_KEY, get_connection


def migrate_settings(conn):
    conn.execute(
        "INSERT INTO settings (key, value) VALUES ('modelKeepAlive', '5m') "
        "ON CONFLICT(key) DO NOTHING"
    )
    conn.executemany(
        "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO NOTHING",
        (
            ("auto_save_prompts", "true"),
            ("semantic_auto_save", "true"),
            ("seen_autosave_tip", "false"),
            ("auto_backup_frequency", "weekly"),
            ("last_auto_backup_date", ""),
            ("enable_semantic_cache", "true"),
            ("web_fallback_enabled", "true"),
            ("enable_external_apis", "true"),
            ("default_location", ""),
            ("default_region", ""),
            ("default_city", ""),
            ("ui_font", "Instrument Sans"),
            ("worker_supervisor_model", "qwen3.5:4b"),
            ("worker_router_model", "qwen3:1.7b"),
            ("worker_librarian_model", "nomic-embed-text"),
            ("worker_architect_model", "qwen2.5-coder:7b"),
            ("worker_judge_model", "qwen3:4b"),
            ("worker_scout_model", "lfm3-vl:2b"),
            ("worker_scribe_model", "base"),
            ("enable_worker_routing", "true"),
            ("enable_subconscious", "true"),
            ("subconscious_batch_size", "5"),
        ),
    )
    conn.execute(
        "UPDATE settings SET value = '5' "
        "WHERE key = 'subconscious_batch_size' "
        "AND CAST(value AS INTEGER) < 5"
    )
    conn.execute(
        "UPDATE settings SET value = 'true' WHERE key = 'enable_external_apis'"
    )
    smart_features_migration = conn.execute(
        "SELECT 1 FROM settings WHERE key = ?",
        (SMART_FEATURES_MIGRATION_KEY,),
    ).fetchone()
    if not smart_features_migration:
        conn.execute(
            "UPDATE settings SET value = 'true' WHERE key IN "
            "('enable_semantic_cache', 'web_fallback_enabled', "
            "'auto_save_prompts', 'semantic_auto_save')"
        )
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, 'true')",
            (SMART_FEATURES_MIGRATION_KEY,),
        )
    for key, old_model, replacement in (
        ("worker_supervisor_model", "gemma4:e2b", "qwen3.5:4b"),
        ("worker_router_model", "qwen2.5:1.5b", "qwen3:1.7b"),
        ("worker_router_model", "qwen2.5:0.5b", "qwen3:1.7b"),
        (
            "worker_architect_model",
            "qwen2.5-coder:1.5b",
            "qwen2.5-coder:7b",
        ),
        ("worker_judge_model", "qwen3.5:2b", "qwen3:4b"),
        ("worker_judge_model", "ms-marco-MiniLM-L6-v2", "qwen3:4b"),
        ("worker_judge_model", "qwen2.5:0.5b", "qwen3:4b"),
        ("worker_judge_model", "qwen3:0.6b", "qwen3:4b"),
        ("worker_scout_model", "moondream2", "lfm3-vl:2b"),
        ("worker_scout_model", "moondream", "lfm3-vl:2b"),
    ):
        conn.execute(
            "UPDATE settings SET value = ? WHERE key = ? AND value = ?",
            (replacement, key, old_model),
        )
    # Scribe now uses faster-whisper model names; normalize text-model
    # values left by earlier builds so the row shows a usable download.
    conn.execute(
        "UPDATE settings SET value = 'base' WHERE key = 'worker_scribe_model' "
        "AND value NOT IN ('tiny', 'base', 'small', 'medium', 'large-v3')"
    )

    prompt_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(prompt_library)")
    }
    if "embedding" not in prompt_columns:
        conn.execute("ALTER TABLE prompt_library ADD COLUMN embedding TEXT")
    if "usage_count" not in prompt_columns:
        conn.execute(
            "ALTER TABLE prompt_library "
            "ADD COLUMN usage_count INTEGER NOT NULL DEFAULT 0"
        )
    if "auto_saved" not in prompt_columns:
        conn.execute(
            "ALTER TABLE prompt_library "
            "ADD COLUMN auto_saved INTEGER NOT NULL DEFAULT 0"
        )


def create_database_backup(target_path: str) -> None:
    if not target_path.strip():
        raise ValueError("A backup target path is required.")

    database_path = Path(db.DB_PATH)
    if not database_path.is_file():
        raise FileNotFoundError(f"The Nogic database does not exist: {database_path}")

    target = Path(target_path).expanduser()
    if target.resolve() == database_path.resolve():
        raise ValueError("The backup target cannot be the live database.")
    output_path = (
        target.with_name(f".{target.name}.{uuid4().hex}.tmp")
        if target.exists()
        else target
    )

    try:
        connection = sqlite3.connect(str(database_path))
        try:
            connection.execute("VACUUM INTO ?", (str(output_path),))
        finally:
            connection.close()
        if output_path != target:
            os.replace(output_path, target)
    except BaseException:
        output_path.unlink(missing_ok=True)
        raise


def restore_database_from(source_path: str) -> None:
    if not source_path.strip():
        raise ValueError("A database backup path is required.")

    source = Path(source_path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"The database backup does not exist: {source}")

    source_connection = sqlite3.connect(str(source))
    try:
        result = source_connection.execute("PRAGMA quick_check").fetchone()
        if result is None or result[0] != "ok":
            raise ValueError("The selected file is not a valid SQLite database.")
    finally:
        source_connection.close()

    pre_restore_backup = (
        Path(tempfile.gettempdir()) / f"nogic_pre_restore_{uuid4().hex}.db"
    )
    create_database_backup(str(pre_restore_backup))

    database_path = Path(db.DB_PATH)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    staged_database = database_path.with_name(
        f".{database_path.name}.{uuid4().hex}.restore"
    )
    try:
        shutil.copy2(source, staged_database)
        staged_connection = sqlite3.connect(str(staged_database))
        try:
            result = staged_connection.execute("PRAGMA quick_check").fetchone()
            if result is None or result[0] != "ok":
                raise ValueError("The selected file is not a valid SQLite database.")
        finally:
            staged_connection.close()

        os.replace(staged_database, database_path)
        for suffix in ("-wal", "-shm"):
            Path(f"{database_path}{suffix}").unlink(missing_ok=True)
    finally:
        staged_database.unlink(missing_ok=True)


def get_settings():
    """Return current preferences, excluding the legacy fallback model."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT key, value FROM settings WHERE key != 'fallbackModel'"
        ).fetchall()
    return {row["key"]: row["value"] for row in rows}


def save_setting(key, value):
    if key == "enable_external_apis":
        value = "true"
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
