"""Message persistence, semantic cache storage, and FTS synchronization."""

import json
from datetime import datetime
from uuid import uuid4

from db import get_connection


def migrate_messages(conn):
    message_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(messages)")
    }
    added_parent_id = "parent_id" not in message_columns
    if added_parent_id:
        conn.execute("ALTER TABLE messages ADD COLUMN parent_id TEXT")
        legacy_chats = conn.execute("SELECT DISTINCT chat_id FROM messages").fetchall()
        for legacy_chat in legacy_chats:
            legacy_messages = conn.execute(
                "SELECT id FROM messages WHERE chat_id = ? "
                "ORDER BY created_at ASC, rowid ASC",
                (legacy_chat["chat_id"],),
            ).fetchall()
            previous_id = None
            for legacy_message in legacy_messages:
                conn.execute(
                    "UPDATE messages SET parent_id = ? WHERE id = ?",
                    (previous_id, legacy_message["id"]),
                )
                previous_id = legacy_message["id"]
    if "sources" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN sources TEXT")
    if "plant_data" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN plant_data TEXT")
    if "site_data" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN site_data TEXT")
    if "weather_data" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN weather_data TEXT")
    if "weather_location" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN weather_location TEXT")
    if "web_sources" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN web_sources TEXT")
    if "thinking" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN thinking TEXT")
    if "attachments" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN attachments TEXT")
    if "file_path" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN file_path TEXT")
    if "file_size" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN file_size INTEGER")
    if "file_type" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN file_type TEXT")
    if "template_type" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN template_type TEXT")
    if "skill" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN skill TEXT")
    if "unverified_web" not in message_columns:
        conn.execute(
            "ALTER TABLE messages ADD COLUMN unverified_web INTEGER NOT NULL DEFAULT 0"
        )
    if "cached" not in message_columns:
        conn.execute(
            "ALTER TABLE messages ADD COLUMN cached INTEGER NOT NULL DEFAULT 0"
        )
    fts_count = conn.execute("SELECT count(*) FROM messages_fts").fetchone()[0]
    if fts_count == 0:
        conn.execute(
            "INSERT INTO messages_fts (message_id, chat_id, content) "
            "SELECT id, chat_id, content FROM messages"
        )


def save_message(
    chat_id,
    role,
    content,
    sources=None,
    plant_data=None,
    site_data=None,
    thinking=None,
    attachments=None,
    file_path=None,
    web_sources=None,
    file_size=None,
    file_type=None,
    skill=None,
    message_id=None,
    parent_id=None,
    template_type=None,
    unverified_web=False,
    cached=False,
    weather_data=None,
    weather_location=None,
):
    # Keep empty reasoning as NULL so old and non-reasoning messages stay light.
    thinking_text = thinking if isinstance(thinking, str) and thinking.strip() else None
    stored_file_path = (
        file_path if isinstance(file_path, str) and file_path.strip() else None
    )
    stored_file_size = (
        file_size
        if isinstance(file_size, int)
        and not isinstance(file_size, bool)
        and file_size >= 0
        else None
    )
    stored_file_type = (
        file_type if isinstance(file_type, str) and file_type.strip() else None
    )
    stored_template_type = (
        template_type
        if isinstance(template_type, str) and template_type.strip()
        else None
    )
    stored_skill = skill if isinstance(skill, str) and skill.strip() else None
    stored_unverified_web = 1 if unverified_web is True else 0
    stored_cached = 1 if cached is True else 0
    stored_weather_location = (
        weather_location
        if isinstance(weather_location, str) and weather_location.strip()
        else None
    )
    stored_message_id = message_id or uuid4().hex
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO messages "
            "(id, chat_id, role, content, sources, plant_data, site_data, "
            "weather_data, weather_location, web_sources, thinking, attachments, "
            "file_path, file_size, file_type, skill, "
            "template_type, unverified_web, cached, created_at, parent_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                stored_message_id,
                chat_id,
                role,
                content,
                json.dumps(sources) if sources is not None else None,
                json.dumps(plant_data) if plant_data is not None else None,
                json.dumps(site_data) if site_data is not None else None,
                json.dumps(weather_data) if weather_data is not None else None,
                stored_weather_location,
                json.dumps(web_sources) if web_sources is not None else None,
                thinking_text,
                json.dumps(attachments) if attachments is not None else None,
                stored_file_path,
                stored_file_size,
                stored_file_type,
                stored_skill,
                stored_template_type,
                stored_unverified_web,
                stored_cached,
                datetime.now().isoformat(),
                parent_id,
            ),
        )
    return stored_message_id


def get_all_cache_embeddings() -> list[dict[str, str]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, question_text, embedding, payload_json "
            "FROM semantic_cache ORDER BY created_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def insert_cache_entry(
    id: str,
    question: str,
    embedding: list[float],
    payload_json: str,
) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO semantic_cache "
            "(id, question_text, embedding, payload_json, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                id,
                question,
                json.dumps(embedding),
                payload_json,
                datetime.now().isoformat(),
            ),
        )


def clear_semantic_cache() -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM semantic_cache")


def get_messages(chat_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, chat_id, role, content, sources, plant_data, site_data, "
            "weather_data, weather_location, "
            "web_sources, thinking, "
            "attachments, file_path, file_size, file_type, skill, template_type, created_at, "
            "parent_id, unverified_web, cached "
            "FROM messages WHERE chat_id = ? ORDER BY created_at ASC, rowid ASC",
            (chat_id,),
        ).fetchall()
    messages = []
    for row in rows:
        message = dict(row)
        message["sources"] = (
            json.loads(message["sources"]) if message["sources"] else []
        )
        message["plant_data"] = (
            json.loads(message["plant_data"]) if message["plant_data"] else []
        )
        message["site_data"] = (
            json.loads(message["site_data"]) if message["site_data"] else None
        )
        message["weather_data"] = (
            json.loads(message["weather_data"]) if message["weather_data"] else None
        )
        message["web_sources"] = (
            json.loads(message["web_sources"]) if message["web_sources"] else []
        )
        # Always a string: the frontend validator rejects null.
        message["thinking"] = message["thinking"] or ""
        message["attachments"] = (
            json.loads(message["attachments"]) if message["attachments"] else []
        )
        # Always a string: the frontend validator rejects null.
        message["file_path"] = message["file_path"] or ""
        message["unverified_web"] = bool(message["unverified_web"])
        message["cached"] = bool(message["cached"])
        messages.append(message)
    return messages
