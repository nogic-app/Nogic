import logging
from collections.abc import Callable

from dispatch_chat_support import resolve_chat_model
from dispatch_runtime import (
    get_settings,
    handle_model_action,
    ollama,
    start_speed_test,
)

logger = logging.getLogger(__name__)


def check_embedding_model(
    model_name: str | None = None,
) -> dict[str, bool | str]:
    try:
        selected_model = (
            model_name.strip()
            if isinstance(model_name, str)
            else (
                get_settings().get(
                    "worker_librarian_model", "nomic-embed-text"
                )
                or ""
            ).strip()
        )
        if not selected_model or selected_model.casefold() == "none":
            return {"installed": False}
        installed_models = ollama.list().models
        selected_with_latest = (
            selected_model if ":" in selected_model else f"{selected_model}:latest"
        )
        installed = any(
            (
                model.get("model") or model.get("name")
                if isinstance(model, dict)
                else getattr(model, "model", None) or getattr(model, "name", None)
            )
            in {selected_model, selected_with_latest}
            for model in installed_models
        )
        return {"installed": installed}
    except Exception:
        logger.exception("Could not check whether the embedding model is installed.")
        return {"installed": False}


def handle_models(
    action: object,
    req: dict[str, object],
    send_response: Callable[[dict[str, object]], None],
) -> bool:

    if not isinstance(action, str):
        return False
    req_id = req.get("id")

    if action == "check_embedding_model":
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": check_embedding_model(req.get("model_name")),
            }
        )
        return True

    if action in (
        "get_ollama_status",
        "get_installed_models",
        "delete_model",
        "get_loaded_models",
        "get_app_usage",
        "get_model_capabilities",
        "apply_combo",
        "pull_model",
        "cancel_pull",
    ):
        handle_model_action(action, req)
        return True

    if action == "run_speed_test":
        start_speed_test(req_id, resolve_chat_model(req))
        return True

    return False
