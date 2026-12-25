"""SQLite-backed handoff notes between sequentially loaded workers."""

import json
import sys
from datetime import datetime
from typing import Any

from db import get_connection


def write_scratchpad(
    session_id: str,
    worker: str,
    summary: str,
    payload: dict[str, Any] | None = None,
) -> None:
    """Save what a worker did so the next worker can pick up."""
    if not session_id.strip() or not worker.strip() or not summary.strip():
        raise ValueError("Scratchpad session, worker, and summary are required.")
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO worker_scratchpad "
            "(session_id, worker_name, summary, payload_json, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                session_id,
                worker,
                summary,
                json.dumps(payload, ensure_ascii=False) if payload is not None else None,
                datetime.now().isoformat(),
            ),
        )
    print(
        f"[SCRATCHPAD] Wrote {worker} summary for session {session_id}",
        file=sys.stderr,
        flush=True,
    )


def read_scratchpad(session_id: str) -> dict[str, dict[str, Any]]:
    """Return each worker's latest summary and optional structured payload."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT worker_name, summary, payload_json FROM worker_scratchpad "
            "WHERE session_id = ? ORDER BY id DESC",
            (session_id,),
        ).fetchall()
    summaries: dict[str, dict[str, Any]] = {}
    for row in rows:
        worker = str(row["worker_name"])
        if worker in summaries:
            continue
        payload = json.loads(row["payload_json"]) if row["payload_json"] else None
        summaries[worker] = {"summary": str(row["summary"]), "payload": payload}
    return summaries


def build_scratchpad_prompt(session_id: str, worker: str = "next") -> str:
    """Format prior worker summaries as compact context for the next worker."""
    scratchpad = read_scratchpad(session_id)
    if not scratchpad:
        return ""
    print(
        f"[SCRATCHPAD] Injected {len(scratchpad)} prior summaries into "
        f"{worker} prompt",
        file=sys.stderr,
        flush=True,
    )
    lines = ["Previous workers' summaries:"]
    for worker_name, value in scratchpad.items():
        lines.append(f"- {worker_name.upper()}: {value['summary']}")
    return "\n".join(lines)


def clear_scratchpad(session_id: str) -> None:
    """Remove handoff notes after a chat generation completes."""
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM worker_scratchpad WHERE session_id = ?",
            (session_id,),
        )
