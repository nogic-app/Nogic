"""Detect worker model sizes and the app-wide presentation quality tier."""

from __future__ import annotations

import logging
import re
import time

import ollama

from db import get_settings

logger = logging.getLogger(__name__)
_CACHE_TTL = 60.0
_cache: dict[str, object] = {}
_cache_at = 0.0
_cache_signature = ""


def detect_model_size(model_name: str) -> float | None:
    """Return a model parameter size in billions, or None when unavailable."""
    if not isinstance(model_name, str) or not model_name.strip():
        return None
    try:
        response = ollama.show(model_name.strip())
    except Exception:
        return None
    if hasattr(response, "details"):
        details = getattr(response, "details", None)
    elif isinstance(response, dict):
        details = response.get("details")
    else:
        details = None
    if isinstance(details, dict):
        raw = details.get("parameter_size")
    else:
        raw = getattr(details, "parameter_size", None)
    if not isinstance(raw, str):
        return None
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(B|M)", raw, re.IGNORECASE)
    if not match:
        return None
    value = float(match.group(1))
    size_b = value / 1000 if match.group(2).upper() == "M" else value
    return size_b


def calculate_worker_tier(size_b: float, role: str) -> int:
    role_name = role.casefold()
    if role_name in {"librarian", "scribe"}:
        return 3
    thresholds = {
        "supervisor": ((3.0, 2), (7.0, 3)),
        "architect": ((2.0, 2), (7.0, 3)),
        "judge": ((1.0, 2), (4.0, 3)),
        "router": ((1.0, 2), (3.0, 3)),
        "scout": ((1.5, 2), (7.0, 3)),
    }
    if role_name not in thresholds:
        return 1
    size = float(size_b)
    if size < thresholds[role_name][0][0]:
        return 1
    if size < thresholds[role_name][1][0]:
        return thresholds[role_name][0][1]
    return thresholds[role_name][1][1]


def get_overall_tier() -> dict[str, object]:
    global _cache, _cache_at, _cache_signature
    now = time.monotonic()
    settings = get_settings()
    try:
        installed_models = ollama.list().models
    except ConnectionError:
        logger.warning("Ollama is offline while checking installed worker models.")
        installed_models = []
    installed_models_set: set[str] = set()
    for installed in installed_models:
        name = (
            installed.get("model") or installed.get("name")
            if isinstance(installed, dict)
            else getattr(installed, "model", None) or getattr(installed, "name", None)
        )
        if isinstance(name, str) and name.strip():
            normalized = name.strip()
            installed_models_set.add(normalized)
            if normalized.endswith(":latest"):
                installed_models_set.add(normalized.removesuffix(":latest"))
    try:
        from whisper_actions import get_whisper_models

        installed_models_set.update(get_whisper_models())
    except OSError:
        logger.exception("Could not check installed faster-whisper models.")

    signature = "|".join(
        str(settings.get(key) or "")
        for key in (
            "worker_supervisor_model",
            "worker_architect_model",
            "worker_judge_model",
            "worker_router_model",
            "worker_scout_model",
            "worker_librarian_model",
            "worker_scribe_model",
        )
    ) + "|" + "|".join(sorted(installed_models_set))
    if _cache and signature == _cache_signature and now - _cache_at < _CACHE_TTL:
        return dict(_cache)

    roles = (
        ("supervisor", "worker_supervisor_model"),
        ("architect", "worker_architect_model"),
        ("judge", "worker_judge_model"),
        ("router", "worker_router_model"),
        ("scout", "worker_scout_model"),
        ("librarian", "worker_librarian_model"),
        ("scribe", "worker_scribe_model"),
    )
    workers: dict[str, dict[str, object]] = {}
    missing: list[str] = []
    for role, key in roles:
        model = str(settings.get(key) or "").strip()
        installed = bool(
            model
            and (
                model in installed_models_set
                or (
                    ":" not in model
                    and f"{model}:latest" in installed_models_set
                )
            )
        )
        size_b = detect_model_size(model) if model and installed and role != "scribe" else None
        if not model:
            tier = 1
        elif role == "scribe" or role == "librarian":
            tier = 3
        else:
            tier = calculate_worker_tier(size_b or 0.0, role) if size_b is not None else 1
        workers[role] = {
            "model": model or None,
            "size_b": size_b,
            "tier": tier,
            "installed": installed,
        }
        if size_b is None and role not in {"scribe", "librarian"}:
            missing.append(role)

    overall = min(
        int(workers[role]["tier"])
        for role in ("supervisor", "architect", "judge", "router", "scout")
    )
    labels = {1: "Basic", 2: "Standard", 3: "Enhanced"}
    scout = workers["scout"]
    supervisor = workers["supervisor"]
    result: dict[str, object] = {
        "tier": overall,
        "tier_label": labels[overall],
        "workers": workers,
        "missing_workers": missing,
        "capabilities": {
            "scout_image_validation": bool(overall >= 2 and scout["size_b"] is not None),
            "supervisor_rich_queries": bool(supervisor["tier"] >= 2),
            "judge_content_review": bool(workers["judge"]["tier"] >= 2),
            "multi_chart_decks": bool(workers["architect"]["tier"] >= 2),
            "max_hero_images": 1 if overall == 1 else 2 if overall == 2 else 3,
        },
    }
    logger.info(
        "[CAPABILITIES] Detected %s tier with %s installed worker models.",
        labels[overall],
        sum(bool(worker["installed"]) for worker in workers.values()),
    )
    _cache = result
    _cache_at = now
    _cache_signature = signature
    return dict(result)
