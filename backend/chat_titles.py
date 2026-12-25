"""Background chat-title generation, isolated from the chat context."""

import json
import re
import sys
import time
from typing import Any

import ollama

from db import get_connection

TITLE_OPTIONS = {"num_predict": 10, "temperature": 0.0, "num_ctx": 512}
TITLE_TIMEOUT_SECONDS = 10


def _log(message: str) -> None:
    print(f"DeepThink: {message}", file=sys.stderr, flush=True)


def _fallback_title(user_prompt: str) -> str:
    """Return a deterministic title when Ollama cannot answer."""
    return (" ".join(user_prompt.split()[:4]).strip().capitalize() or "New Chat")[:50]


def _title_from_response(response: Any) -> str | None:
    raw_title = (
        response.get("response")
        if hasattr(response, "get")
        else getattr(response, "response", None)
    )
    if not isinstance(raw_title, str):
        return None
    title = raw_title.strip().strip("\"'")
    title = title.replace("\"", "").replace("'", "")
    title = re.sub(r"^(?:Title|Chat title)\s*:\s*", "", title, flags=re.IGNORECASE)
    words = title.split()
    if len(words) > 6:
        title = " ".join(words[:4])
    else:
        title = " ".join(words)
    if not title or "error" in title.lower():
        return None
    return title[:50]


def generate_title_async(
    chat_id: str,
    user_prompt: str,
    model: str,
    keep_alive: str = "5m",
) -> None:
    """Generate an isolated title after Ollama releases the chat context."""
    time.sleep(0.5)
    prompt = (
        "Create a short, 2-4 word title for a chat that starts with this question. "
        "Output ONLY the title text, no quotes, no punctuation, no explanations. "
        f"Question: {user_prompt}"
    )
    new_title = _fallback_title(user_prompt)
    try:
        title_client = ollama.Client(timeout=TITLE_TIMEOUT_SECONDS)
        response = title_client.generate(
            model=model,
            prompt=prompt,
            options=TITLE_OPTIONS,
            keep_alive=keep_alive,
        )
        new_title = _title_from_response(response) or new_title
    except Exception as error:
        _log(f"title generation failed; using prompt fallback: {error}")

    try:
        with get_connection() as conn:
            conn.execute(
                "UPDATE chats SET title = ? WHERE id = ? AND title = 'New Chat'",
                (new_title, chat_id),
            )
        print(json.dumps({
            "type": "chat_title_updated",
            "chat_id": chat_id,
            "new_title": new_title,
        }), flush=True)
    except Exception as error:
        _log(f"title persistence failed: {error}")
