"""Atomic checkpoint storage for resumable golden eval runs."""

import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def partial_path(run_id: str) -> Path:
    return RESULTS_DIR / f"{run_id}.partial.json"


def final_path(run_id: str) -> Path:
    return RESULTS_DIR / f"{run_id}.json"


def _atomic_write(path: Path, content: str) -> None:
    """Write through a temporary file, then replace the destination."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise


def checkpoint_entry(result: dict[str, Any]) -> dict[str, Any]:
    """Return a result with the fields required in a checkpoint."""
    entry = dict(result)
    entry["id"] = str(entry.get("id", ""))
    entry.setdefault("category", "")
    entry.setdefault("pass", False)
    entry.setdefault("skip", False)
    entry.setdefault("score", 0.0)
    entry.setdefault("reason", "")
    if "duration_sec" not in entry:
        entry["duration_sec"] = entry.get("duration_seconds", 0.0)
    entry.setdefault("timestamp", _now())
    return entry


def save_partial(state: dict[str, Any]) -> Path:
    """Atomically write the run checkpoint after each completed test."""
    path = partial_path(str(state["run_id"]))
    payload = dict(state)
    payload["updated_at"] = _now()
    payload["results"] = [
        checkpoint_entry(item) for item in state.get("results", [])
    ]
    _atomic_write(path, json.dumps(payload, indent=2, ensure_ascii=False))
    return path


def load_partial(run_id: str) -> dict[str, Any] | None:
    """Load a checkpoint, or return None when the run id is unknown."""
    path = partial_path(run_id)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def write_final(
    run_id: str, timestamp: str, results: list[dict[str, Any]]
) -> Path:
    """Write the completed run result with the existing results schema."""
    path = final_path(run_id)
    entries = [checkpoint_entry(item) for item in results]
    data = {"timestamp": timestamp, "run_id": run_id, "results": entries}
    _atomic_write(path, json.dumps(data, indent=2, ensure_ascii=False))
    return path


def load_previous(exclude: Path | None = None) -> dict[str, Any] | None:
    """Return the newest completed result that is not the current run."""
    for path in sorted(RESULTS_DIR.glob("*.json"), reverse=True):
        if path == exclude or path.name.endswith(".partial.json"):
            continue
        return json.loads(path.read_text(encoding="utf-8"))
    return None
