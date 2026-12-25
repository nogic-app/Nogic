"""Model pull/cancel/speed-test actions plus the model action dispatcher.

Read-only Ollama queries live in `model_queries.py`; their public names are
re-exported here so existing importers keep working.
"""

import json
import logging
import re
import subprocess
import threading

from combo_actions import apply_combo
from errors import classify
from model_queries import (
    delete_model,
    get_app_usage,
    get_installed_models,
    get_loaded_models,
    get_model_capabilities,
    get_ollama_status,
    model_supports_vision,
    unload_model,
)
from ollama_errors import ollama_offline_error
from usage_stats import run_speed_test

__all__ = [
    "apply_combo",
    "delete_model",
    "get_app_usage",
    "get_installed_models",
    "get_loaded_models",
    "get_model_capabilities",
    "get_ollama_status",
    "handle_model_action",
    "model_supports_vision",
    "start_speed_test",
    "unload_model",
]

logger = logging.getLogger(__name__)


_OUTPUT_LOCK = threading.Lock()
_PULL_LOCK = threading.Lock()
_ACTIVE_PULLS: dict[str, subprocess.Popen[str]] = {}
_CANCELLED_PULLS: set[str] = set()


def _emit(message: dict[str, object]) -> None:
    with _OUTPUT_LOCK:
        print(json.dumps(message, ensure_ascii=False), flush=True)


def _finish_pull(request_id: str, model_name: str, process: subprocess.Popen[str]) -> None:
    try:
        ollama_offline = False
        output_lines: list[str] = []
        if process.stdout is not None:
            for line in process.stdout:
                status = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line).strip()
                if status:
                    output_lines.append(status)
                    ollama_offline = ollama_offline or any(
                        marker in status.lower()
                        for marker in (
                            "connection refused",
                            "connection error",
                            "could not connect",
                            "ollama server not responding",
                        )
                    )
                    _emit({"type": "pull_progress", "id": request_id, "status": status[:160]})
        return_code = process.wait()
        with _PULL_LOCK:
            cancelled = request_id in _CANCELLED_PULLS
        offline = return_code != 0 and not cancelled and ollama_offline
        stderr_output = "\n".join(output_lines)
        data: dict[str, object] = ollama_offline_error() if offline else {
            "success": return_code == 0 and not cancelled,
            "cancelled": cancelled,
            "model_name": model_name,
        }
        if return_code != 0 and not cancelled and not offline:
            data["error"] = next(
                (line for line in reversed(output_lines) if "error" in line.casefold()),
                stderr_output or f"ollama pull exited with code {return_code}",
            )
        _emit({"type": "response", "id": request_id, "data": data})
    except Exception as error:
        logger.exception("Failed while pulling model %s.", model_name)
        payload = classify(error)
        _emit({"type": "error", "id": request_id,
               "payload": payload, "error": payload["message"]})
    finally:
        with _PULL_LOCK:
            _ACTIVE_PULLS.pop(request_id, None)
            _CANCELLED_PULLS.discard(request_id)


def _start_pull(request_id: str, model_name: object) -> dict[str, str] | None:
    if not isinstance(request_id, str) or not request_id.strip():
        raise ValueError("A request id is required to pull a model.")
    if not isinstance(model_name, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._:/-]*", model_name
    ):
        raise ValueError("The model name contains unsupported characters.")
    if get_ollama_status()["status"] == "offline":
        return ollama_offline_error()

    process: subprocess.Popen[str] | None = None
    try:
        process = subprocess.Popen(
            ["ollama", "pull", model_name],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            text=True,
        )
        with _PULL_LOCK:
            _ACTIVE_PULLS[request_id] = process
        threading.Thread(
            target=_finish_pull,
            args=(request_id, model_name, process),
            daemon=True,
        ).start()
    except Exception as error:
        logger.exception("Could not start pull for model %s.", model_name)
        with _PULL_LOCK:
            _ACTIVE_PULLS.pop(request_id, None)
        try:
            if process is not None and process.poll() is None:
                process.terminate()
        except Exception:
            logger.exception("Could not stop incomplete pull for model %s.", model_name)
        return {"success": False, "model_name": model_name, "error": str(error)}
    return None


def _cancel_pull(request_id: object) -> bool:
    if not isinstance(request_id, str) or not request_id.strip():
        raise ValueError("The pull request id is required.")
    # Whisper downloads use the same request ids but run inside the sidecar
    # process instead of an Ollama subprocess.
    try:
        from whisper_actions import cancel_whisper_download
    except Exception:
        logger.exception("Could not load the Whisper cancellation helper.")
        whisper_cancelled = False
    else:
        whisper_cancelled = cancel_whisper_download(request_id)
    with _PULL_LOCK:
        process = _ACTIVE_PULLS.get(request_id)
        if process is None or process.poll() is not None:
            return whisper_cancelled
        _CANCELLED_PULLS.add(request_id)
        process.terminate()
        return True


def _finish_speed_test(request_id: object, model: str) -> None:
    try:
        _emit({"type": "response", "id": request_id, "data": run_speed_test(model)})
    except Exception as error:
        logger.exception("The speed test failed for model %s.", model)
        payload = classify(error)
        _emit({"type": "error", "id": request_id,
               "payload": payload, "error": payload["message"]})


def start_speed_test(request_id: object, model: object) -> None:
    """Run the speed test in the background so polling requests still answer."""
    if not isinstance(model, str) or not model.strip():
        raise ValueError("Select a model before running the speed test.")
    threading.Thread(
        target=_finish_speed_test,
        args=(request_id, model.strip()),
        daemon=True,
    ).start()


def handle_model_action(action: str, request: dict[str, object]) -> None:
    request_id = request.get("id")
    if action == "get_ollama_status":
        data = get_ollama_status(request.get("model_name"))
    elif action == "get_installed_models":
        data = get_installed_models()
    elif action == "delete_model":
        data = delete_model(request.get("model_name"))
    elif action == "unload_model":
        data = unload_model(request.get("model_name"))
    elif action == "get_loaded_models":
        data = get_loaded_models()
    elif action == "get_app_usage":
        data = get_app_usage()
    elif action == "get_model_capabilities":
        model_name = request.get("model_name")
        if isinstance(model_name, str) and model_name.strip():
            data = get_model_capabilities(model_name)
        else:
            from model_capabilities import get_overall_tier

            data = get_overall_tier()
    elif action == "pull_model":
        data = _start_pull(request_id, request.get("model_name"))
        if data is None:
            return
    elif action == "cancel_pull":
        data = {"success": _cancel_pull(request.get("pull_request_id"))}
    elif action == "apply_combo":
        raw_combo = request.get("combo")
        if isinstance(raw_combo, str):
            try:
                raw_combo = json.loads(raw_combo)
            except json.JSONDecodeError as error:
                raise ValueError("The combo preset must be valid JSON.") from error
        data = apply_combo(raw_combo)
    else:
        raise ValueError(f"Unknown model action: {action}")
    _emit({"type": "response", "id": request_id, "data": data})
