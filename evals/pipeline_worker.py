"""Execute a single chat-pipeline eval with app persistence disabled."""

import json
import os
import sqlite3
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SENTINEL = "__NOGIC_EVAL_RESULT__"


@contextmanager
def _readonly_connection(database_path: Path):
    uri = f"{database_path.resolve().as_uri()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    try:
        yield connection
    finally:
        connection.rollback()
        connection.close()


def _create_fixture_database(db: Any, output_dir: Path, law_fixture: Path) -> Path:
    database_path = output_dir / "fixture.db"
    content = law_fixture.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError(f"Law fixture is empty: {law_fixture}")
    connection = sqlite3.connect(database_path)
    try:
        db.create_schema(connection)
        connection.execute(
            "INSERT INTO law_articles "
            "(law_name, article_num, content, page_num, sub_law, country) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("Sample Fixture Law", "1", content, 1, None, "INT"),
        )
        connection.commit()
    finally:
        connection.close()
    return database_path


def main() -> None:
    test = json.loads(sys.stdin.read())
    output_dir = Path(os.environ["NOGIC_EVAL_OUTPUT_DIR"])
    tempfile.tempdir = str(output_dir)
    sys.path.insert(0, str(ROOT / "backend"))
    import db

    law_fixture = os.environ.get("NOGIC_EVAL_LAW_FIXTURE")
    plants_fixture = os.environ.get("NOGIC_EVAL_PLANTS_FIXTURE")
    if law_fixture and plants_fixture:
        database_path = _create_fixture_database(db, output_dir, Path(law_fixture))
        import plant_search

        plant_search.PLANTS_PATH = plants_fixture
        db.DB_PATH = str(database_path)
    else:
        database_path = Path(db.DB_PATH)
        if not database_path.is_file():
            raise FileNotFoundError(f"App database does not exist: {database_path}")
    original_connection = db.get_connection
    db.get_connection = lambda: _readonly_connection(database_path)
    for module in list(sys.modules.values()):
        if getattr(module, "get_connection", None) is original_connection:
            module.get_connection = db.get_connection

    import db_settings

    original_get_settings = db_settings.get_settings

    def get_eval_settings() -> dict[str, Any]:
        settings = original_get_settings()
        settings["worker_supervisor_model"] = os.environ.get(
            "NOGIC_EVAL_SUPERVISOR_MODEL", "qwen3:1.7b"
        )
        return settings

    db_settings.get_settings = get_eval_settings
    db.get_settings = get_eval_settings

    import subconscious

    subconscious.distill_chat_qa = lambda *_args, **_kwargs: None
    import chat_attachments
    import chat_pipeline

    original_pptx = chat_attachments.generate_pptx_skill

    def generate_pptx(*args: Any, **kwargs: Any) -> dict[str, Any]:
        kwargs.update(output_dir=str(output_dir), session_id=None, interactive=False)
        return original_pptx(*args, **kwargs)

    chat_attachments.generate_pptx_skill = generate_pptx
    model = str(
        db_settings.get_settings().get("worker_supervisor_model") or "qwen3.5:4b"
    )
    events: list[dict[str, Any]] = []
    expected = test.get("expected", {})
    skills = {
        "pptx": "pptx",
        "pdf": "pdf",
        "docx": "word",
        "word": "word",
        "xlsx": "excel",
        "excel": "excel",
    }
    skill = skills.get(str(expected.get("format", "")).casefold())
    if not skill:
        skill = str(test.get("skill") or "").strip() or None
    response = chat_pipeline.run_chat(
        model=model,
        question=test["prompt"],
        messages=[{"role": "user", "content": test["prompt"]}],
        modes=test.get("modes", {}),
        emit=events.append,
        req_id=test["id"],
        skill=skill if expected.get("type") == "file_generated" else None,
        title=str(test["id"]),
        session_id=None,
    )
    payload = {
        "type": "chat_done",
        "content": response.get("answer", ""),
        "sources": response.get("sources", []),
        "plant_data": response.get("plant_data", []),
        "site_data": response.get("site_data"),
        "file_path": response.get("generated_file_path"),
        "file_size": response.get("generated_file_size"),
        "file_type": response.get("generated_file_type"),
        "worker_steps": [
            event for event in events if event.get("type") == "worker_step"
        ],
    }
    print(SENTINEL + json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
