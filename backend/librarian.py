import math
import sys
from typing import Any

import ollama

from db import get_settings
from worker_events import Emit, emit_worker_step


def get_embedding(
    text: str,
    emit_event: Emit | None = None,
    req_id: Any = None,
) -> list[float] | None:
    settings = get_settings()
    configured_model = settings.get("worker_librarian_model", "nomic-embed-text")
    model_name = configured_model.strip() if isinstance(configured_model, str) else ""
    if settings.get("enable_worker_routing", "true") != "true":
        return None
    if not model_name or model_name.casefold() == "none":
        print(
            f"DEBUG LIBRARIAN: Model {model_name or 'None'} unavailable",
            file=sys.stderr,
        )
        return None

    try:
        emit_worker_step(
            emit_event,
            req_id,
            "Librarian",
            "Searching memory...",
        )
        response = ollama.embeddings(model=model_name, prompt=text)
        embedding = (
            response.get("embedding")
            if isinstance(response, dict)
            else getattr(response, "embedding", None)
        )
        if not isinstance(embedding, list) or not embedding or any(
            not isinstance(value, (int, float)) or isinstance(value, bool)
            for value in embedding
        ):
            raise TypeError("Ollama returned an invalid embedding.")
        result = [float(value) for value in embedding]
        if any(not math.isfinite(value) for value in result):
            raise ValueError("Ollama returned a non-finite embedding.")
        return result
    except Exception:  # noqa: BLE001 - Ollama clients can raise transport and model errors.
        print(
            f"DEBUG LIBRARIAN: Model {model_name} unavailable",
            file=sys.stderr,
        )
        return None
