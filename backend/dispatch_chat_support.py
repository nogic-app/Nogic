from dispatch_runtime import (
    _cosine_similarity,
    get_all_cache_embeddings,
    get_settings,
    json,
    librarian,
    logger,
    math,
    ollama,
)


def find_cached_payload(
    question: str, emit_event=None, req_id: object = None
) -> tuple[str | None, list[float] | None]:
    embedding = librarian.get_embedding(question, emit_event, req_id)
    if embedding is None:
        return (None, None)
    best_payload_json = None
    best_similarity = 0.93
    for entry in get_all_cache_embeddings():
        try:
            cached_embedding = json.loads(entry["embedding"])
        except (TypeError, json.JSONDecodeError):
            logger.warning(
                "Ignoring invalid semantic-cache embedding for entry %s.", entry["id"]
            )
            continue
        if not isinstance(cached_embedding, list) or any(
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or (not math.isfinite(value))
            for value in cached_embedding
        ):
            logger.warning(
                "Ignoring invalid semantic-cache embedding for entry %s.", entry["id"]
            )
            continue
        similarity = _cosine_similarity(
            embedding, [float(value) for value in cached_embedding]
        )
        if (
            similarity > best_similarity
            and isinstance(entry["payload_json"], str)
            and entry["payload_json"].strip()
        ):
            best_similarity = similarity
            best_payload_json = entry["payload_json"]
    return (best_payload_json, embedding)


def resolve_chat_model(request: dict[str, object]) -> str:
    """Pick the model for a chat request without silently assuming a default."""
    requested = request.get("model")
    if isinstance(requested, str) and requested.strip():
        return requested.strip()
    saved = get_settings().get("activeModel")
    if isinstance(saved, str) and saved.strip():
        return saved.strip()
    try:
        installed = ollama.list().models
    except Exception:  # noqa: BLE001
        logger.exception("Could not list installed Ollama models.")
        installed = []
    for entry in installed:
        name = getattr(entry, "model", None)
        if isinstance(name, str) and name.strip():
            return name.strip()
    raise ValueError("No model is selected. Choose a model in Settings.")
