"""Read-only checks for resources required by golden eval cases."""

import json
import sqlite3
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "backend" / "data"
DATABASE = ROOT / "backend" / "nogic.db"
OLLAMA_TAGS_URL = "http://127.0.0.1:11434/api/tags"
WEATHER_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=34.02&longitude=-6.84&current=temperature_2m"
)


def _has_json_rows(path: Path) -> bool:
    if not path.is_file():
        return False
    with open(path, encoding="utf-8") as data_file:
        rows = json.load(data_file)
    return isinstance(rows, list) and bool(rows)


def _database_state() -> tuple[bool, dict[str, str]]:
    if not DATABASE.is_file():
        return False, {}
    connection = sqlite3.connect(f"{DATABASE.resolve().as_uri()}?mode=ro", uri=True)
    try:
        try:
            law_count = connection.execute(
                "SELECT count(*) FROM law_articles"
            ).fetchone()[0]
        except sqlite3.OperationalError as error:
            if "no such table" not in str(error).casefold():
                raise
            law_count = 0
        try:
            settings = dict(
                connection.execute(
                    "SELECT key, value FROM settings WHERE key IN (?, ?)",
                    ("worker_scout_model", "worker_architect_model"),
                ).fetchall()
            )
        except sqlite3.OperationalError as error:
            if "no such table" not in str(error).casefold():
                raise
            settings = {}
        return law_count > 0, settings
    finally:
        connection.close()


def _ollama_models() -> set[str]:
    request = urllib.request.Request(OLLAMA_TAGS_URL, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=1) as response:
            payload: dict[str, Any] = json.loads(response.read().decode("utf-8"))
    except OSError:
        return set()
    models = payload.get("models", [])
    if not isinstance(models, list):
        return set()
    return {
        model["name"]
        for model in models
        if isinstance(model, dict) and isinstance(model.get("name"), str)
    }


def _has_internet() -> bool:
    request = urllib.request.Request(WEATHER_URL, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=1) as response:
            return response.status == 200
    except OSError:
        return False


def _has_loi_22_07() -> bool:
    """True if any law article belongs to Loi 22-07."""
    if not DATABASE.is_file():
        return False
    connection = sqlite3.connect(f"{DATABASE.resolve().as_uri()}?mode=ro", uri=True)
    try:
        try:
            count = connection.execute(
                "SELECT count(*) FROM law_articles WHERE "
                "law_name LIKE '%22-07%' OR law_name LIKE '%22.07%'"
            ).fetchone()[0]
        except sqlite3.OperationalError:
            return False
        return count > 0
    finally:
        connection.close()


def available_resources() -> set[str]:
    """Return the names of resources currently available to the app."""
    law_library, settings = _database_state()
    models = _ollama_models()
    return {
        resource
        for resource, is_available in (
            ("law_library", law_library),
            ("plant_table", _has_json_rows(DATA_DIR / "plants.json")),
            ("la_corpus", _has_json_rows(DATA_DIR / "nogic_la_corpus.json")),
            ("internet", _has_internet()),
            ("loi_22_07", _has_loi_22_07()),
            (
                "scout_model",
                settings.get("worker_scout_model", "lfm3-vl:2b") in models,
            ),
            (
                "architect_model",
                settings.get("worker_architect_model", "qwen2.5-coder:7b") in models,
            ),
        )
        if is_available
    }
