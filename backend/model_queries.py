"""Read-only Ollama model queries: status, inventory, capabilities, usage."""

import json
import logging
import urllib.error
import urllib.request

import ollama
from ollama._types import ResponseError

from ollama_errors import ollama_offline_error

logger = logging.getLogger(__name__)


def get_ollama_status(model_name: object = None) -> dict[str, object]:
    """Return whether Ollama is offline, idle, or has the selected model loaded."""
    try:
        request = urllib.request.Request(
            "http://127.0.0.1:11434/api/tags",
            method="GET",
        )
        with urllib.request.urlopen(request, timeout=1) as response:
            if response.status != 200:
                raise RuntimeError(f"Ollama /api/tags returned HTTP {response.status}.")
            tags_data = json.loads(response.read().decode())

        ps_request = urllib.request.Request(
            "http://127.0.0.1:11434/api/ps",
            method="GET",
        )
        with urllib.request.urlopen(ps_request, timeout=1) as response:
            if response.status != 200:
                raise RuntimeError(f"Ollama /api/ps returned HTTP {response.status}.")
            ps_data = json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Ollama returned HTTP {error.code}.") from error
    except (ConnectionError, urllib.error.URLError, TimeoutError):
        return {"status": "offline", "models": [], "loaded_models": []}

    models = (
        [
            model["name"]
            for model in tags_data.get("models", [])
            if isinstance(model, dict) and isinstance(model.get("name"), str)
        ]
        if isinstance(tags_data, dict)
        else []
    )
    loaded_models = (
        [
            model.get("model") or model.get("name")
            for model in ps_data.get("models", [])
            if isinstance(model, dict)
            and isinstance(model.get("model") or model.get("name"), str)
        ]
        if isinstance(ps_data, dict)
        else []
    )

    def normalized_name(name: str) -> str:
        normalized = name.strip().casefold()
        return normalized if ":" in normalized else f"{normalized}:latest"

    selected_model = model_name.strip() if isinstance(model_name, str) else ""
    is_loaded = bool(selected_model) and any(
        normalized_name(loaded_name) == normalized_name(selected_model)
        for loaded_name in loaded_models
    )
    return {
        "status": "active" if is_loaded else "sleeping",
        "models": models,
        "loaded_models": loaded_models,
    }


def get_installed_models() -> list[str]:
    try:
        models_list = [model.model for model in ollama.list().models]
        return models_list
    except ConnectionError:
        logger.warning("Could not fetch installed Ollama models; Ollama may be offline.")
        return []
    except Exception:
        logger.warning(
            "Failed to fetch installed Ollama models; Ollama may be offline.",
            exc_info=True,
        )
        return []


def delete_model(model_name: object) -> dict[str, object]:
    if not isinstance(model_name, str) or not model_name.strip():
        raise ValueError("A model name is required to delete a model.")
    try:
        ollama.delete(model_name.strip())
        return {"success": True}
    except ConnectionError:
        return ollama_offline_error()
    except Exception:
        logger.exception("Failed to delete Ollama model %s.", model_name)
        raise


def unload_model(model_name: object) -> dict[str, object]:
    if not isinstance(model_name, str) or not model_name.strip():
        return {"success": False, "error": "A model name is required to unload a model."}
    try:
        ollama.generate(model=model_name.strip(), prompt="", keep_alive=0)
        return {"success": True}
    except ConnectionError:
        return ollama_offline_error()
    except Exception as error:
        logger.exception("Failed to unload Ollama model %s.", model_name)
        return {"success": False, "error": str(error)}


def get_loaded_models() -> list[str] | dict[str, str]:
    """Names of the models currently held in memory by Ollama."""
    try:
        response = ollama.ps()
    except ConnectionError:
        return ollama_offline_error()
    except Exception:
        logger.exception("Failed to fetch loaded Ollama models.")
        raise
    loaded: list[str] = []
    for entry in getattr(response, "models", None) or []:
        name = getattr(entry, "model", None) or getattr(entry, "name", None)
        if isinstance(name, str) and name.strip():
            loaded.append(name.strip())
    return loaded


def get_app_usage() -> dict[str, object]:
    """Return the loaded Ollama model and its measured VRAM footprint."""
    try:
        response = ollama.ps()
    except ConnectionError:
        return ollama_offline_error()
    except Exception:
        logger.exception("Failed to fetch Ollama model usage.")
        raise
    entries = getattr(response, "models", None) or []
    for entry in entries:
        model_name = getattr(entry, "model", None) or getattr(entry, "name", None)
        size_vram = getattr(entry, "size_vram", None)
        if not isinstance(model_name, str) or not isinstance(size_vram, int):
            continue
        size_gb = size_vram / (1024**3)
        return {
            "model_vram": f"{size_gb:.1f} GB",
            "model_vram_gb": size_gb,
            "model_name": model_name,
        }
    return {"model_vram": None, "model_vram_gb": None, "model_name": None}


def get_model_capabilities(
    model_name: object,
) -> list[str] | dict[str, object]:
    """Return Ollama's capability list for a model, e.g. ["completion", "vision"]."""
    if not isinstance(model_name, str) or not model_name.strip():
        return []
    try:
        response = ollama.show(model_name.strip())
        capabilities = getattr(response, "capabilities", None)
        if capabilities is None and hasattr(response, "get"):
            capabilities = response.get("capabilities")
        if not isinstance(capabilities, (list, tuple)):
            return []
        return [
            capability.lower()
            for capability in capabilities
            if isinstance(capability, str) and capability.strip()
        ]
    except ResponseError as error:
        if getattr(error, "status_code", None) == 404:
            return {
                "model": model_name.strip(),
                "available": False,
                "error": "not_installed",
                "capabilities": [],
                "context_length": None,
            }
        raise
    except ConnectionError:
        return ollama_offline_error()
    except Exception:
        logger.exception("Failed to read capabilities for %s.", model_name)
        return {
            "model": model_name.strip(),
            "available": False,
            "error": "unknown_ollama_error",
        }


def model_supports_vision(model_name: str) -> bool:
    result = get_model_capabilities(model_name)
    return isinstance(result, list) and "vision" in result
