"""Persistence helpers for learned prompts and subconscious settings."""

import json
import logging
import math
import sys
import threading
import traceback
from datetime import datetime
from typing import Any
from uuid import uuid4

from db import get_connection

logger = logging.getLogger(__name__)
_dynamic_qa_lock = threading.Lock()
_dynamic_qa_cap = 5_000


def get_learning_setting(key: str, default: str) -> str:
    if not isinstance(key, str) or not key.strip():
        raise ValueError("A learning setting key is required.")
    with get_connection() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
    value = row["value"] if row is not None else None
    return value.strip() if isinstance(value, str) and value.strip() else default


def _read_dynamic_qa() -> list[dict[str, Any]]:
    from la_retriever import DYNAMIC_QA_PATH

    try:
        payload = json.loads(DYNAMIC_QA_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return (
        [item for item in payload if isinstance(item, dict)]
        if isinstance(payload, list)
        else []
    )


def save_learned_qa(question: str, answer: str) -> bool:
    """Append one learned Q&A to the shared, FIFO-capped dynamic store."""
    from la_retriever import DYNAMIC_QA_PATH

    question, answer = question.strip(), answer.strip()
    if not question or not answer:
        return False
    with _dynamic_qa_lock:
        entries = _read_dynamic_qa()
        folded = question.casefold()
        if any(
            str(entry.get("question", "")).strip().casefold() == folded
            for entry in entries
        ):
            return False
        entries.append(
            {
                "id": uuid4().hex,
                "question": question,
                "answer": answer,
                "source_type": "learned",
            }
        )
        serialized = json.dumps(
            entries[-_dynamic_qa_cap:], ensure_ascii=False, indent=1
        )
        try:
            temp_path = DYNAMIC_QA_PATH.with_name(f"{DYNAMIC_QA_PATH.name}.tmp")
            temp_path.write_text(serialized, encoding="utf-8")
            temp_path.replace(DYNAMIC_QA_PATH)
        except OSError as error:
            print(
                f"[SUBCONSCIOUS] cannot write {DYNAMIC_QA_PATH.name} ({error}).",
                file=sys.stderr,
                flush=True,
            )
            return False
    return True


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


def _prompt_title(content: str) -> str:
    title = " ".join(content.split())
    return title[:120] or "Frequent prompt"


def auto_save_prompt_if_needed(
    content: str,
    *,
    auto_save: bool,
    semantic_auto_save: bool,
    emit_event=None,
    req_id: object = None,
) -> None:
    if not auto_save or content.lstrip().startswith("/"):
        return

    with get_connection() as conn:
        recent_count = conn.execute(
            "SELECT count(*) FROM ("
            "SELECT content FROM messages WHERE role = 'user' "
            "ORDER BY created_at DESC, id DESC LIMIT 100"
            ") WHERE content = ?",
            (content,),
        ).fetchone()[0]
        existing = conn.execute(
            "SELECT id FROM prompt_library WHERE content = ? LIMIT 1",
            (content,),
        ).fetchone()
        if recent_count >= 3 and existing is None:
            conn.execute(
                "INSERT INTO prompt_library "
                "(id, title, content, created_at, auto_saved) "
                "VALUES (?, ?, ?, ?, 1)",
                (
                    uuid4().hex,
                    _prompt_title(content),
                    content,
                    datetime.now().isoformat(),
                ),
            )

    try:
        if not semantic_auto_save:
            return

        import librarian

        embedding = librarian.get_embedding(content, emit_event, req_id)
        if embedding is None:
            with get_connection() as conn:
                exact_prompt = conn.execute(
                    "SELECT id FROM prompt_library WHERE content = ? LIMIT 1",
                    (content,),
                ).fetchone()
                if exact_prompt is not None:
                    conn.execute(
                        "UPDATE prompt_library SET usage_count = usage_count + 1 "
                        "WHERE id = ?",
                        (exact_prompt["id"],),
                    )
            return
        embedding_json = json.dumps(embedding)
        with get_connection() as conn:
            exact_prompt = conn.execute(
                "SELECT id, embedding FROM prompt_library WHERE content = ? LIMIT 1",
                (content,),
            ).fetchone()
            if exact_prompt is not None and exact_prompt["embedding"] is None:
                conn.execute(
                    "UPDATE prompt_library SET embedding = ? WHERE id = ?",
                    (embedding_json, exact_prompt["id"]),
                )

            best_match_id = None
            best_similarity = 0.0
            rows = conn.execute(
                "SELECT id, embedding FROM prompt_library WHERE embedding IS NOT NULL"
            ).fetchall()
            for row in rows:
                try:
                    saved_embedding = json.loads(row["embedding"])
                except (TypeError, json.JSONDecodeError):
                    logger.warning("Ignoring an invalid prompt-library embedding.")
                    continue
                if not isinstance(saved_embedding, list) or any(
                    not isinstance(value, (int, float))
                    or isinstance(value, bool)
                    or not math.isfinite(value)
                    for value in saved_embedding
                ):
                    logger.warning("Ignoring an invalid prompt-library embedding.")
                    continue
                similarity = cosine_similarity(embedding, saved_embedding)
                if similarity > best_similarity:
                    best_similarity = similarity
                    best_match_id = row["id"]

            if best_match_id is not None and best_similarity > 0.85:
                conn.execute(
                    "UPDATE prompt_library SET usage_count = usage_count + 1 "
                    "WHERE id = ?",
                    (best_match_id,),
                )
            if best_similarity > 0.85 and exact_prompt is None:
                new_prompt = content
                score = best_similarity
                prompt_id = uuid4().hex
                print(
                    f"DEBUG SEMANTIC: Attempting to save '{new_prompt}' "
                    f"with score {score}",
                    file=sys.stderr,
                )
                cursor = conn.execute(
                    "INSERT INTO prompt_library "
                    "(id, title, content, created_at, embedding, auto_saved) "
                    "VALUES (?, ?, ?, ?, ?, 1)",
                    (
                        prompt_id,
                        _prompt_title(new_prompt),
                        new_prompt,
                        datetime.now().isoformat(),
                        embedding_json,
                    ),
                )
                print(
                    f"DEBUG SEMANTIC: SQLite rowcount after insert: {cursor.rowcount}",
                    file=sys.stderr,
                )
                conn.commit()
    except Exception as e:  # noqa: BLE001
        print(f"Could not complete semantic prompt auto-save: {e}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
