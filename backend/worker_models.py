"""Resolve configured worker models to locally installed Ollama models."""

import sys

from model_actions import get_installed_models


def _model_key(name: str) -> str:
    normalized = name.strip().casefold()
    return normalized if ":" in normalized else f"{normalized}:latest"


def resolve_installed_model(
    worker: str,
    preferred: str,
    fallbacks: list[str],
    *,
    allow_any_installed: bool = True,
) -> str:
    """Select a preferred installed model, then a supported fallback."""
    result = get_installed_models()
    installed = sorted(
        model.strip()
        for model in result
        if isinstance(model, str) and model.strip()
    ) if isinstance(result, list) else []
    by_key = {_model_key(model): model for model in installed}
    choices = list(dict.fromkeys([preferred, *fallbacks]))
    for choice in choices:
        model = by_key.get(_model_key(choice)) if choice.strip() else None
        if model is not None:
            if choice != preferred:
                _log_fallback(model, preferred)
            return model
    if allow_any_installed and installed:
        _log_fallback(installed[0], preferred)
        return installed[0]
    raise RuntimeError(
        f"No model installed for {worker}. Run `ollama pull {preferred}` first."
    )


def resolve_supervisor_model(preferred: str | None = None) -> str:
    """Return the best installed Supervisor model without pulling anything."""
    from db import get_settings

    settings = get_settings()
    configured = settings.get("worker_supervisor_model", "qwen3.5:4b")
    default_model = (
        configured if isinstance(configured, str) and configured.strip() else "qwen3.5:4b"
    )
    selected = preferred.strip() if isinstance(preferred, str) else ""
    primary = selected or default_model
    return resolve_installed_model(
        "Supervisor",
        primary,
        [
            "qwen3.5:4b",
            "gemma4:e2b",
            "gemma4:e4b",
            "qwen3:4b",
            default_model,
        ],
    )


def resolve_judge_model(preferred: str | None = None) -> str:
    """Return the best installed Judge model, keeping validation best-effort."""
    from db import get_settings

    configured = get_settings().get("worker_judge_model", "qwen3:4b")
    default_model = (
        configured if isinstance(configured, str) and configured.strip() else "qwen3:4b"
    )
    selected = preferred.strip() if isinstance(preferred, str) else ""
    primary = selected or default_model
    try:
        return resolve_installed_model(
            "Judge",
            primary,
            ["qwen3:4b", "qwen3.5:2b", "qwen3:0.6b", default_model],
        )
    except RuntimeError as error:
        print(f"[WORKER] {error}", file=sys.stderr, flush=True)
        return primary


def _log_fallback(model: str, preferred: str) -> None:
    print(
        f"[WORKER] Using {model} (fallback from {preferred})",
        file=sys.stderr,
        flush=True,
    )
