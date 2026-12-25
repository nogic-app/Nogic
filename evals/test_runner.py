"""Execute one golden eval in an isolated chat-pipeline process."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from scoring import score_test

ROOT = Path(__file__).resolve().parents[1]
TEST_TIMEOUT_SECONDS = 180  # was 90; document generation can exceed 90s
EVAL_SUPERVISOR_MODEL = "qwen3:1.7b"
SENTINEL = "__NOGIC_EVAL_RESULT__"


def _timestamp() -> str:
    return datetime.now(UTC).isoformat()


def _safe_id(test_id: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", test_id)
    if not safe or safe in {".", ".."}:
        raise ValueError(f"Invalid eval id for a temporary directory: {test_id!r}")
    return safe


def run_one(test: dict[str, Any], resources: set[str]) -> dict[str, Any]:
    test_id = str(test["id"])
    test_pack = test.get("pack", "universal")
    skipped_models = test.get("skip_for_models", [])
    if EVAL_SUPERVISOR_MODEL.casefold() in {
        model.strip().casefold()
        for model in skipped_models
        if isinstance(model, str)
    }:
        return {
            "id": test_id,
            "category": test["category"],
            "pack": test_pack,
            "prompt": test["prompt"],
            "pass": False,
            "skip": True,
            "reason": f"excluded for model: {EVAL_SUPERVISOR_MODEL}",
            "status": "skipped",
            "timestamp": _timestamp(),
        }
    available = set(resources)
    if test_pack == "data_dependent":
        available.update({"law_library", "plant_table"})
        available.discard("loi_22_07")
    precheck = score_test(test, {}, available)
    if precheck.get("skip"):
        return {
            "id": test_id,
            "category": test["category"],
            "pack": test_pack,
            "prompt": test["prompt"],
            **precheck,
            "status": "skipped",
            "timestamp": _timestamp(),
        }
    if str(precheck.get("reason", "")).startswith("invalid_test:"):
        return {
            "id": test_id,
            "category": test["category"],
            "pack": test_pack,
            "prompt": test["prompt"],
            **precheck,
            "status": "invalid_test",
            "failure_kind": "invalid_test",
            "timestamp": _timestamp(),
        }
    temp_dir = Path(tempfile.gettempdir()) / f"nogic_eval_{_safe_id(test_id)}"
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    temp_dir.mkdir(parents=True)
    env = os.environ.copy()
    env["NOGIC_EVAL_OUTPUT_DIR"] = str(temp_dir)
    env["NOGIC_EVAL_SUPERVISOR_MODEL"] = EVAL_SUPERVISOR_MODEL
    env["PYTHONIOENCODING"] = "utf-8"
    if test_pack == "data_dependent":
        fixtures = ROOT / "evals" / "fixtures"
        env["NOGIC_EVAL_LAW_FIXTURE"] = str(fixtures / "sample_law.txt")
        env["NOGIC_EVAL_PLANTS_FIXTURE"] = str(fixtures / "sample_plants.json")
    started = time.monotonic()
    run_options: dict[str, Any] = {}
    if os.name == "nt":
        run_options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        run_options["start_new_session"] = True
    try:
        process = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("pipeline_worker.py"))],
            input=json.dumps(test, ensure_ascii=False),
            text=True,
            encoding="utf-8",
            capture_output=True,
            cwd=ROOT,
            env=env,
            timeout=TEST_TIMEOUT_SECONDS,
            check=False,
            **run_options,
        )
        duration = time.monotonic() - started
        marker = next(
            (
                line[len(SENTINEL) :]
                for line in reversed(process.stdout.splitlines())
                if line.startswith(SENTINEL)
            ),
            None,
        )
        if marker is None or process.returncode != 0:
            details = process.stderr.strip()[-1200:] or process.stdout.strip()[-1200:]
            raise RuntimeError(
                str(details) or f"Worker exited with code {process.returncode}"
            )
        payload = json.loads(marker)
        if "worker_steps" not in payload:
            payload["worker_steps"] = []
        score = score_test(test, payload, available)
        result = {
            "id": test_id,
            "category": test["category"],
            "pack": test_pack,
            "prompt": test["prompt"],
            **score,
            "duration_seconds": round(duration, 3),
            "duration_sec": round(duration, 3),
            "response": payload,
            "timestamp": _timestamp(),
        }
        if score.get("pass") is not True and not score.get("skip"):
            result["failure_kind"] = "answer_failure"
        return result
    except subprocess.TimeoutExpired:
        duration = time.monotonic() - started
        return {
            "id": test_id,
            "category": test["category"],
            "pack": test_pack,
            "prompt": test["prompt"],
            "pass": False,
            "skip": False,
            "score": 0.0,
            "status": "error",
            "failure_kind": "runner_error",
            "reason": f"Test exceeded {TEST_TIMEOUT_SECONDS}s and was terminated",
            "duration_seconds": round(duration, 3),
            "duration_sec": round(duration, 3),
            "timestamp": _timestamp(),
        }
    except (
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        ImportError,
        KeyError,
        IndexError,
    ) as error:
        duration = round(time.monotonic() - started, 3)
        return {
            "id": test_id,
            "category": test["category"],
            "pack": test_pack,
            "prompt": test["prompt"],
            "pass": False,
            "skip": False,
            "score": 0.0,
            "status": "error",
            "failure_kind": (
                "model_failure" if isinstance(error, RuntimeError) else "runner_error"
            ),
            "reason": f"{type(error).__name__}: {error}",
            "duration_seconds": duration,
            "duration_sec": duration,
            "timestamp": _timestamp(),
        }
