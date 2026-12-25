"""Download and manage faster-whisper models for the Scribe worker."""

import logging
import shutil
import threading
from pathlib import Path

from errors import classify
from model_actions import _emit
from runtime_paths import APP_DATA_ROOT

logger = logging.getLogger(__name__)

WHISPER_CACHE_DIR = APP_DATA_ROOT / "models" / "whisper"
WHISPER_MODEL_NAMES = ("tiny", "base", "small", "medium", "large-v3")
WHISPER_REPO_PREFIX = "models--Systran--faster-whisper-"

_DOWNLOAD_LOCK = threading.Lock()
_MODEL_DOWNLOAD_LOCK = threading.Lock()
_ACTIVE_DOWNLOADS: dict[str, threading.Event] = {}


class _CancelledDownload(Exception):
    pass


def _model_name(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("A Whisper model name is required.")
    name = value.strip()
    if name not in WHISPER_MODEL_NAMES:
        raise ValueError(f"Unsupported Whisper model '{name}'.")
    return name


def _model_directory(model_name: str) -> Path:
    return WHISPER_CACHE_DIR / f"{WHISPER_REPO_PREFIX}{model_name}"


def _has_model_files(directory: Path) -> bool:
    return directory.is_dir() and any(directory.rglob("model.bin"))


def get_whisper_models() -> list[str]:
    """Return the faster-whisper model sizes already cached locally."""
    if not WHISPER_CACHE_DIR.is_dir():
        return []
    installed: list[str] = []
    for entry in WHISPER_CACHE_DIR.iterdir():
        if not entry.name.startswith(WHISPER_REPO_PREFIX):
            continue
        name = entry.name[len(WHISPER_REPO_PREFIX):]
        if name and _has_model_files(entry):
            installed.append(name)
    return sorted(installed)


def _start_heartbeat(request_id: str, model_name: str) -> threading.Event:
    stopped = threading.Event()

    def heartbeat() -> None:
        while not stopped.wait(10):
            _emit({
                "type": "pull_progress",
                "id": request_id,
                "status": (
                    f"Downloading Whisper {model_name} from Hugging Face..."
                ),
            })

    threading.Thread(target=heartbeat, daemon=True).start()
    return stopped


def _cancellable_tqdm(cancel_event: threading.Event):
    from faster_whisper.utils import disabled_tqdm

    class CancellableTqdm(disabled_tqdm):
        def update(self, n: float = 1) -> None:
            if cancel_event.is_set():
                raise _CancelledDownload()
            super().update(n)

    return CancellableTqdm


def _emit_cancelled(request_id: str, model_name: str) -> None:
    _emit({
        "type": "response",
        "id": request_id,
        "data": {
            "success": False,
            "cancelled": True,
            "model_name": model_name,
        },
    })


def _finish_download(
    request_id: str,
    model_name: str,
    cancel_event: threading.Event,
) -> None:
    heartbeat_stop = _start_heartbeat(request_id, model_name)
    try:
        _emit({
            "type": "pull_progress",
            "id": request_id,
            "status": f"Downloading Whisper {model_name} from Hugging Face...",
        })
        import faster_whisper.utils as whisper_utils
        from faster_whisper import WhisperModel

        WHISPER_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        with _MODEL_DOWNLOAD_LOCK:
            if cancel_event.is_set():
                raise _CancelledDownload()
            default_tqdm = whisper_utils.disabled_tqdm
            whisper_utils.disabled_tqdm = _cancellable_tqdm(cancel_event)
            try:
                model = WhisperModel(
                    model_name,
                    download_root=str(WHISPER_CACHE_DIR),
                )
            finally:
                whisper_utils.disabled_tqdm = default_tqdm
        del model
        if cancel_event.is_set():
            raise _CancelledDownload()
        _emit({
            "type": "pull_progress",
            "id": request_id,
            "status": f"Whisper {model_name} downloaded 100%",
        })
        _emit({
            "type": "response",
            "id": request_id,
            "data": {
                "success": True,
                "cancelled": False,
                "model_name": model_name,
            },
        })
    except _CancelledDownload:
        _emit_cancelled(request_id, model_name)
    except ImportError as error:
        logger.exception("Whisper download support is unavailable.")
        _emit({
            "type": "response",
            "id": request_id,
            "data": {
                "success": False,
                "cancelled": False,
                "model_name": model_name,
                "error": (
                    "Whisper download support is unavailable. Reinstall Nogic "
                    "or run 'pip install -r backend/requirements.txt'."
                ),
            },
        })
        logger.debug("Whisper import failure: %s", error)
    except Exception as error:
        if cancel_event.is_set():
            _emit_cancelled(request_id, model_name)
            return
        logger.exception("Failed to download Whisper model %s.", model_name)
        payload = classify(error)
        _emit({
            "type": "error",
            "id": request_id,
            "payload": payload,
            "error": payload["message"],
        })
    finally:
        heartbeat_stop.set()
        with _DOWNLOAD_LOCK:
            _ACTIVE_DOWNLOADS.pop(request_id, None)


def _start_download(request_id: object, model_name: object) -> dict[str, object] | None:
    if not isinstance(request_id, str) or not request_id.strip():
        raise ValueError("A request id is required to download a Whisper model.")
    model = _model_name(model_name)
    cancel_event = threading.Event()
    with _DOWNLOAD_LOCK:
        if request_id in _ACTIVE_DOWNLOADS:
            return {"success": False, "error": "This download is already running."}
        _ACTIVE_DOWNLOADS[request_id] = cancel_event
    threading.Thread(
        target=_finish_download,
        args=(request_id, model, cancel_event),
        daemon=True,
    ).start()
    return None


def cancel_whisper_download(request_id: object) -> bool:
    """Signal a Whisper download to stop before it reports success."""
    if not isinstance(request_id, str):
        return False
    with _DOWNLOAD_LOCK:
        cancel_event = _ACTIVE_DOWNLOADS.get(request_id)
        if cancel_event is None:
            return False
        cancel_event.set()
        return True


def delete_whisper_model(model_name: object) -> dict[str, object]:
    name = _model_name(model_name)
    directory = _model_directory(name)
    shutil.rmtree(directory, ignore_errors=True)
    if directory.exists():
        raise RuntimeError(
            f"Could not remove Whisper {name}. Close active transcription tasks "
            "and try again."
        )
    return {"success": True, "model_name": name}


def handle_whisper_action(action: str, request: dict[str, object]) -> None:
    request_id = request.get("id")
    if action == "download_whisper_model":
        data = _start_download(request_id, request.get("model_name"))
        if data is None:
            return
    elif action == "get_whisper_models":
        data = get_whisper_models()
    elif action == "delete_whisper_model":
        data = delete_whisper_model(request.get("model_name"))
    else:
        raise ValueError(f"Unknown Whisper action: {action}")
    _emit({"type": "response", "id": request_id, "data": data})
