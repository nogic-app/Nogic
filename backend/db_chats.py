"""Chat and project CRUD, message-tree context, and chat migrations."""

import sys
from datetime import datetime
from uuid import uuid4

from db import get_connection


def migrate_chat_schema(conn):
    project_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(projects)")
    }
    if "is_pinned" not in project_columns:
        conn.execute(
            "ALTER TABLE projects ADD COLUMN is_pinned INTEGER NOT NULL DEFAULT 0"
        )
    chat_columns = {row["name"] for row in conn.execute("PRAGMA table_info(chats)")}
    chat_schema = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'chats'"
    ).fetchone()
    if (
        chat_schema
        and chat_schema["sql"]
        and "PROJECT_ID TEXT NOT NULL" in chat_schema["sql"].upper()
    ):
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("ALTER TABLE chats RENAME TO chats_legacy")
        conn.execute(
            """
            CREATE TABLE chats (
                id TEXT PRIMARY KEY,
                project_id TEXT,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                is_pinned INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (project_id) REFERENCES projects(id)
            )
            """
        )
        conn.execute(
            "INSERT INTO chats (id, project_id, title, created_at, is_pinned) "
            "SELECT id, project_id, title, created_at, is_pinned FROM chats_legacy"
        )
        conn.execute("DROP TABLE chats_legacy")
        conn.execute("PRAGMA foreign_keys = ON")
        chat_columns = {row["name"] for row in conn.execute("PRAGMA table_info(chats)")}
    if "is_pinned" not in chat_columns:
        conn.execute(
            "ALTER TABLE chats ADD COLUMN is_pinned INTEGER NOT NULL DEFAULT 0"
        )
    if "context_start_id" not in chat_columns:
        conn.execute("ALTER TABLE chats ADD COLUMN context_start_id TEXT")


def create_chat(project_id=None, title="New Chat"):
    chat = {
        "id": str(uuid4()),
        "project_id": project_id,
        "title": title,
        "created_at": datetime.now().isoformat(),
        "is_pinned": False,
    }
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO chats (id, project_id, title, created_at, is_pinned) "
            "VALUES (?, ?, ?, ?, 0)",
            (chat["id"], chat["project_id"], chat["title"], chat["created_at"]),
        )
    return chat


def create_project(name, chat_ids=None):
    project = {
        "id": str(uuid4()),
        "name": name,
        "created_at": datetime.now().isoformat(),
        "is_pinned": False,
    }
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, created_at, is_pinned) VALUES (?, ?, ?, 0)",
            (project["id"], project["name"], project["created_at"]),
        )
        if chat_ids:
            placeholders = ",".join("?" for _ in chat_ids)
            conn.execute(
                f"UPDATE chats SET project_id = ? WHERE id IN ({placeholders})",
                (project["id"], *chat_ids),
            )
    return project


def add_chat_to_project(chat_id, project_id):
    with get_connection() as conn:
        project = conn.execute(
            "SELECT id FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if project is None:
            raise ValueError("The requested project was not found.")
        result = conn.execute(
            "UPDATE chats SET project_id = ? WHERE id = ?",
            (project_id, chat_id),
        )
    if result.rowcount != 1:
        raise ValueError("The requested chat was not found.")
    return True


def set_chat_pinned(chat_id, is_pinned):
    with get_connection() as conn:
        result = conn.execute(
            "UPDATE chats SET is_pinned = ? WHERE id = ?",
            (1 if is_pinned else 0, chat_id),
        )
    return result.rowcount == 1


def clear_chat_context(chat_id):
    """Set the visible latest message as the start of the new AI context."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id FROM messages WHERE chat_id = ? "
            "ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (chat_id,),
        ).fetchone()
        result = conn.execute(
            "UPDATE chats SET context_start_id = ? WHERE id = ?",
            (row["id"] if row else None, chat_id),
        )
    return result.rowcount == 1


def set_project_pinned(project_id, is_pinned):
    with get_connection() as conn:
        result = conn.execute(
            "UPDATE projects SET is_pinned = ? WHERE id = ?",
            (1 if is_pinned else 0, project_id),
        )
    return result.rowcount == 1


def rename_chat(chat_id, new_title):
    with get_connection() as conn:
        result = conn.execute(
            "UPDATE chats SET title = ? WHERE id = ?",
            (new_title, chat_id),
        )
    return result.rowcount == 1


def rename_project(project_id, new_name):
    with get_connection() as conn:
        result = conn.execute(
            "UPDATE projects SET name = ? WHERE id = ?",
            (new_name, project_id),
        )
    return result.rowcount == 1


def delete_project(project_id):
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM messages WHERE chat_id IN (SELECT id FROM chats WHERE project_id = ?)",
            (project_id,),
        )
        conn.execute("DELETE FROM chats WHERE project_id = ?", (project_id,))
        result = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return result.rowcount == 1


def insert_message(conn, chat_id, role, content, message_id=None, parent_id=None):
    """Insert a plain branch message using the caller's transaction."""
    stored_message_id = message_id or uuid4().hex
    conn.execute(
        "INSERT INTO messages (id, chat_id, role, content, created_at, parent_id) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            stored_message_id,
            chat_id,
            role,
            content,
            datetime.now().isoformat(),
            parent_id,
        ),
    )
    return stored_message_id


def delete_message_branch(chat_id, message_id):
    """Delete one message and its descendants without touching sibling branches."""
    with get_connection() as conn:
        conn.execute(
            """
            WITH RECURSIVE descendants(id) AS (
                SELECT id FROM messages WHERE id = ? AND chat_id = ?
                UNION
                SELECT messages.id
                FROM messages
                JOIN descendants ON messages.parent_id = descendants.id
                WHERE messages.chat_id = ?
            )
            DELETE FROM messages WHERE id IN (SELECT id FROM descendants)
            """,
            (message_id, chat_id, chat_id),
        )


def build_active_branch(chat_id, active_leaf_id=None):
    """Return one message path from the chat root through the selected leaf."""
    from db_messages import get_messages

    messages = get_messages(chat_id)
    messages_by_id = {message["id"]: message for message in messages}
    if active_leaf_id is not None and active_leaf_id not in messages_by_id:
        print(
            f"WARNING: active_leaf_id {active_leaf_id} not found in DB. "
            "Falling back to latest message.",
            file=sys.stderr,
        )
        active_leaf_id = None

    if active_leaf_id is None:
        with get_connection() as conn:
            latest_message = conn.execute(
                "SELECT id FROM messages WHERE chat_id = ? "
                "ORDER BY created_at DESC, rowid DESC LIMIT 1",
                (chat_id,),
            ).fetchone()
        if latest_message is None:
            return []
        active_leaf_id = latest_message["id"]

    branch = []
    visited = set()
    current_id = active_leaf_id
    while current_id is not None:
        if current_id in visited:
            raise ValueError("The message history contains a parent cycle.")
        visited.add(current_id)
        current_message = messages_by_id.get(current_id)
        if current_message is None:
            raise ValueError("The message history references a missing parent.")
        branch.append(current_message)
        current_id = current_message["parent_id"]

    branch.reverse()
    return branch
