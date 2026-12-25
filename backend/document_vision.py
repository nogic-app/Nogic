"""Scout dispatch and vision-capability checks for attachment Q&A."""

import logging
from typing import Any

import ollama

from db import get_settings
from model_actions import get_installed_models, model_supports_vision
from worker_events import Emit, emit_error_event

logger = logging.getLogger(__name__)

LOCAL_MODEL_FAILURE = (
    "Error: The local model failed to process this document. Please check if "
    "Ollama is running and the model is installed."
)

SCOUT_SYSTEM_PROMPT = (
    "Describe the attached image or images in detail for another assistant. "
    "Include visible objects, layout, spatial relationships, and relevant "
    "features. Transcribe only text that is clearly legible; if text is "
    "unclear, say it is unreadable rather than guessing. Do not invent names, "
    "labels, numbers, or locations. Separate observations from uncertainty, "
    "and do not answer the user's question or infer details that are not visible."
)


def _model_is_installed(model_name: str, installed_models: list[str]) -> bool:
    expected_names = {model_name.casefold()}
    if ":" not in model_name:
        expected_names.add(f"{model_name}:latest".casefold())
    return any(
        isinstance(name, str) and name.casefold() in expected_names
        for name in installed_models
    )


def resolve_scout_model() -> str | None:
    """Return the configured Scout only when routing and its vision model work."""
    settings = get_settings()
    if settings.get("enable_worker_routing", "true") != "true":
        return None
    configured_value = settings.get("worker_scout_model", "")
    configured_model = (
        configured_value.strip() if isinstance(configured_value, str) else ""
    )
    if not configured_model:
        logger.info("Scout model is not configured; using the Supervisor fallback.")
        return None

    try:
        installed_models = get_installed_models()
    except Exception:
        logger.exception("Could not check the configured Scout model.")
        return None
    if not isinstance(installed_models, list) or not _model_is_installed(
        configured_model, installed_models
    ):
        logger.info(
            "Scout model %s is not installed; using the Supervisor fallback.",
            configured_model,
        )
        return None

    try:
        if not model_supports_vision(configured_model):
            logger.info(
                "Scout model %s does not support vision; using the Supervisor fallback.",
                configured_model,
            )
            return None
    except Exception:
        logger.exception("Could not verify Scout vision capability.")
        return None
    return configured_model


def supervisor_supports_vision(model_name: str) -> bool:
    try:
        return model_supports_vision(model_name)
    except Exception:
        logger.exception("Could not verify Supervisor vision capability.")
        return False


def _response_text(response: Any) -> str:
    message = (
        response.get("message")
        if hasattr(response, "get")
        else getattr(response, "message", None)
    )
    value = (
        message.get("content")
        if hasattr(message, "get")
        else getattr(message, "content", None)
    )
    return value if isinstance(value, str) else ""


def scout_image_call(
    model: str,
    question: str,
    image_attachments: list[dict[str, Any]],
    emit: Emit,
    req_id: Any,
) -> str:
    """Return Scout's uncertainty-aware description of the attached images."""
    try:
        response = ollama.chat(
            model=model,
            messages=[
                {"role": "system", "content": SCOUT_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "Analyze the attached image(s) for the Supervisor. "
                        f"The user's question is: {question}"
                    ),
                    "images": [image["data"] for image in image_attachments],
                },
            ],
            options={"num_predict": 1024, "temperature": 0.1},
            stream=False,
        )
    except Exception as error:
        logger.warning(
            "Scout model failed to process an image attachment.",
            exc_info=True,
        )
        emit_error_event(emit, req_id, error)
        return LOCAL_MODEL_FAILURE
    return _response_text(response).strip()
