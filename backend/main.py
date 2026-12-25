import json
import logging
import os
import sys
import threading
import traceback

from dispatch_admin import handle_admin, handle_log_frontend_error
from dispatch_chat import handle_chat
from dispatch_external import handle_external
from dispatch_library import handle_library
from dispatch_models import handle_models
from dispatch_runtime import (
    APP_DATA_ROOT,
    backfill_recueil_sub_laws,
    build_law_system_prompt,
    check_auto_backup,
    emit_error,
    get_law_sources,
    init_db,
    la_retriever,
    log_setup,
    ollama,
    prepare_runtime_data,
    subconscious,
    warn_if_tesseract_missing,
)
from dispatch_settings import handle_detect_region, handle_settings

__all__ = ["build_law_system_prompt", "get_law_sources"]

logger = logging.getLogger(__name__)
_STDOUT_LOCK = threading.Lock()

print(
    f"[BOOT] LA retriever ready: {len(la_retriever._RULES)} rules, "
    f"{len(la_retriever._QAS)} QAs",
    file=sys.stderr,
    flush=True,
)


def send_response(response: dict[str, object]) -> None:
    with _STDOUT_LOCK:
        print(json.dumps(response), flush=True)


def main():
    # Tauri writes UTF-8 to the sidecar's stdin. Windows otherwise decodes the
    # pipe with the legacy ANSI code page, turning "câprier" into "cÃ¢prier".
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    log_setup.init()
    prepare_runtime_data()
    warn_if_tesseract_missing()
    init_db()
    backfill_recueil_sub_laws()
    # Ensure the memory directory exists so "Open folder" in Settings never
    # fails with a missing-directory OS error. Tauri's appDataDir() resolves to
    # %APPDATA%\com.nogic.app (the bundle identifier), so create that exact
    # folder tree rather than a separate ~/.nogic one.
    os.makedirs(APP_DATA_ROOT / "memory", exist_ok=True)
    threading.Thread(
        target=check_auto_backup,
        name="auto-backup-check",
        daemon=True,
    ).start()
    # Idle-triggered synthesis worker; started before the stdin loop so it can
    # keep learning while the sidecar waits for requests.
    threading.Thread(
        target=subconscious.run_forever,
        name="subconscious-worker",
        daemon=True,
    ).start()
    print(
        json.dumps(
            {
                "type": "status",
                "message": "Starting Ollama check...",
            }
        ),
        flush=True,
    )
    try:
        ollama.list()
    except ConnectionError:
        # Ollama being offline at boot is a normal, recoverable state: one
        # calm line instead of a traceback. The app surfaces the offline
        # state where it matters; the sidecar keeps serving requests.
        logger.warning("Initial Ollama check: Ollama is not running yet.")
    except Exception:
        logger.exception("Initial Ollama check failed.")
    print(json.dumps({"type": "status", "message": "Python sidecar ready"}), flush=True)
    for line in sys.stdin:
        action = "unknown"
        req: dict[str, object] = {}
        req_id: object = None
        try:
            req = json.loads(line)
            action = req.get("action")
            req_id = req.get("id")
            if action == "generate_pptx":
                action = "chat"
                req["skill"] = "pptx"

            for handler in (
                handle_chat,
                handle_library,
                handle_settings,
                handle_detect_region,
                handle_models,
                handle_external,
                handle_log_frontend_error,
                handle_admin,
            ):
                if handler(action, req, send_response):
                    break
        except Exception as error:  # noqa: BLE001
            emit_error(req_id, error, send_response)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # noqa: BLE001
        print(
            f"FATAL SIDECAR CRASH: {traceback.format_exc()}",
            file=sys.stderr,
            flush=True,
        )
        logger.critical("Sidecar stopped after an unhandled exception: %s", error)
