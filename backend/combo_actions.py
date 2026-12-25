"""Validate and apply a front-end worker combo preset."""

import logging
import re
from collections.abc import Mapping

import ollama

from db import save_setting

logger = logging.getLogger(__name__)

_WORKER_KEYS = {
    "supervisor": "worker_supervisor_model",
    "router": "worker_router_model",
    "architect": "worker_architect_model",
    "judge": "worker_judge_model",
    "scout": "worker_scout_model",
    "librarian": "worker_librarian_model",
    "scribe": "worker_scribe_model",
}
_MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]*\Z")


def _read_model_name(entry: object) -> str | None:
    value = (
        entry.get("model") or entry.get("name")
        if isinstance(entry, dict)
        else getattr(entry, "model", None) or getattr(entry, "name", None)
    )
    return value.strip() if isinstance(value, str) and value.strip() else None


def _installed_names() -> set[str]:
    try:
        models = ollama.list().models
    except Exception:
        logger.warning("Could not fetch installed Ollama models for combo validation.")
        return set()
    names = {
        name
        for entry in models
        if (name := _read_model_name(entry)) is not None
    }
    names.update(
        name.removesuffix(":latest")
        for name in tuple(names)
        if name.endswith(":latest")
    )
    return names


def _parse_workers(combo: object) -> dict[str, str | None]:
    if not isinstance(combo, Mapping):
        raise ValueError("A combo preset object is required.")
    raw_workers = combo.get("workers")
    if not isinstance(raw_workers, Mapping):
        raise ValueError("The combo preset must include worker assignments.")

    workers: dict[str, str | None] = {}
    for role in _WORKER_KEYS:
        model = raw_workers.get(role)
        if model is None:
            workers[role] = None
        elif isinstance(model, str) and _MODEL_NAME.fullmatch(model.strip()):
            workers[role] = model.strip()
        else:
            raise ValueError(f"The {role} model name is invalid.")
    return workers


def apply_combo(combo: object) -> dict[str, object]:
    """Return missing workers without changing settings; save only a ready combo."""
    from whisper_actions import get_whisper_models

    workers = _parse_workers(combo)
    combo_id = combo.get("id", "custom") if isinstance(combo, Mapping) else "custom"
    logger.info("[COMBO] Validating worker combo %s.", combo_id)
    installed = _installed_names()
    whisper_models = set(get_whisper_models())
    missing: list[dict[str, str]] = []
    unavailable: list[dict[str, str]] = []

    for role, model in workers.items():
        if model is None:
            continue
        if role == "scribe":
            if model not in whisper_models:
                missing.append({"worker": role, "model": model, "provider": "whisper"})
            continue
        if model not in installed and (
            ":" in model or f"{model}:latest" not in installed
        ):
            missing.append({"worker": role, "model": model, "provider": "ollama"})
            continue
        try:
            ollama.show(model)
        except Exception as error:
            logger.exception("Could not validate combo model %s.", model)
            unavailable.append({
                "worker": role,
                "model": model,
                "error": str(error),
            })

    if unavailable:
        return {"success": False, "unavailable_models": unavailable}
    if missing:
        return {"success": False, "missing_models": missing}

    settings = {
        _WORKER_KEYS[role]: model or ""
        for role, model in workers.items()
    }
    settings["activeModel"] = workers["supervisor"] or ""
    try:
        for key, value in settings.items():
            save_setting(key, value)
    except Exception as error:
        logger.exception("Could not persist the selected worker combo.")
        return {
            "success": False,
            "failed_models": [{"worker": "settings", "model": "", "error": str(error)}],
        }
    logger.info("[COMBO] Applied worker combo %s.", combo_id)
    return {"success": True}
