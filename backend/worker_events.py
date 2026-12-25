import sys
from collections.abc import Callable
from typing import Any

from errors import classify

Emit = Callable[[dict[str, Any]], None]


def emit_error_event(emit_event: Emit, req_id: Any, error: Exception) -> None:
    payload = classify(error)
    emit_event({
        "type": "error",
        "id": req_id,
        "error": payload["message"],
        "payload": payload,
    })


def emit_worker_step(
    emit_event: Emit | None,
    req_id: Any,
    worker: str,
    action: str,
) -> None:
    print(
        f"DEBUG WORKER TRACE: {worker} - {action}",
        file=sys.stderr,
        flush=True,
    )
    if emit_event is not None:
        emit_event({
            "type": "worker_step",
            "id": req_id,
            "worker": worker,
            "action": action,
        })
