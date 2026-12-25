from dataclasses import dataclass

from dispatch_chat_support import find_cached_payload, resolve_chat_model
from dispatch_runtime import (
    budget_for_hardware,
    build_active_branch,
    classify_intent,
    extract_gbif_species,
    extract_weather_location,
    get_chat_modes,
    get_connection,
    get_settings,
    get_template_type,
    insert_message,
    json,
    logger,
    sys,
)


@dataclass
class PreparedChat:
    chat_id: str
    skip_save_user: bool
    user_parent_id: str | None
    assistant_parent_id: str | None
    model: str
    modes: dict[str, object]
    temperature: int | float
    num_ctx: int
    persona: str
    keep_alive: str
    budget: dict[str, object]
    messages: list[dict[str, object]]
    user_message: dict[str, object]
    user_message_content: str
    skill: str | None
    template_type: object
    template_id: str | None
    cache_lookup_allowed: bool
    cached_data: dict[str, object] | None
    cache_embedding: list[float] | None
    retry_failed_message_id: str | None = None


def prepare_chat_request(action, req, req_id, send_response) -> PreparedChat | None:
    if not isinstance(action, str):
        return None
    chat_id = req.get("chat_id", "chat_1")
    if not isinstance(chat_id, str):
        raise ValueError("The chat_id must be a string.")  # noqa: TRY004
    skip_save_user = False
    branch_messages = None
    user_parent_id = None
    assistant_parent_id = None
    retry_failed_message_id = None
    retry_parent = None
    if action == "edit_message_and_regenerate":
        message_id = req.get("message_id")
        new_content = req.get("new_content")
        if (
            not isinstance(message_id, str)
            or not message_id.strip()
            or (not isinstance(new_content, str))
            or (not new_content.strip())
        ):
            raise ValueError("A message_id and non-empty new_content are required.")
        with get_connection() as conn:
            target = conn.execute(
                "SELECT role, parent_id FROM messages WHERE chat_id = ? AND id = ?",
                (chat_id, message_id),
            ).fetchone()
            if target is None or target["role"] != "user":
                send_response(
                    {
                        "type": "error",
                        "id": req_id,
                        "payload": {
                            "bucket": "db",
                            "user_message": "Only user messages can be edited. Please refresh the chat and try again.",
                        },
                    }
                )
                return None
            edited_message_id = insert_message(
                conn,
                chat_id,
                "user",
                new_content.strip(),
                parent_id=target["parent_id"],
            )
        branch_messages = build_active_branch(chat_id, edited_message_id)
        assistant_parent_id = edited_message_id
        skip_save_user = True
    elif action == "regenerate_message":
        message_id = req.get("message_id")
        if not isinstance(message_id, str) or not message_id.strip():
            raise ValueError("A message_id is required.")
        print(
            f"DEBUG REGEN: Looking for assistant ID -> {message_id}",
            file=sys.stderr,
            flush=True,
        )
        with get_connection() as conn:
            target = conn.execute(
                "SELECT id, parent_id FROM messages WHERE id = ? AND chat_id = ? AND role = 'assistant'",
                (message_id, chat_id),
            ).fetchone()
        if target is None:
            send_response(
                {
                    "type": "error",
                    "id": req_id,
                    "payload": {
                        "bucket": "db",
                        "user_message": "Could not find the message to regenerate. Please refresh the chat.",
                    },
                }
            )
            return None
        assistant_parent_id = target["parent_id"]
        branch_messages = (
            build_active_branch(chat_id, assistant_parent_id)
            if assistant_parent_id is not None
            else []
        )
        if not branch_messages or branch_messages[-1]["role"] != "user":
            send_response(
                {
                    "type": "error",
                    "id": req_id,
                    "payload": {
                        "bucket": "db",
                        "user_message": "Could not find a user prompt to regenerate from.",
                    },
                }
            )
            return None
        skip_save_user = True
    elif action == "retry_failed_message":
        failed_message_id = req.get("failed_message_id")
        query = req.get("query")
        raw_skill = req.get("skill")
        if (
            not isinstance(failed_message_id, str)
            or not failed_message_id.strip()
            or not isinstance(query, str)
            or not query.strip()
            or not isinstance(raw_skill, str)
            or raw_skill not in {"pdf", "word", "pptx", "excel"}
        ):
            raise ValueError(
                "A failed_message_id, non-empty query, and valid skill are required."
            )
        with get_connection() as conn:
            target = conn.execute(
                "SELECT id, parent_id, file_path FROM messages "
                "WHERE id = ? AND chat_id = ? AND role = 'assistant'",
                (failed_message_id, chat_id),
            ).fetchone()
            retry_parent = (
                conn.execute(
                    "SELECT id, content, skill, template_type "
                    "FROM messages WHERE id = ? AND chat_id = ? AND role = 'user'",
                    (target["parent_id"], chat_id),
                ).fetchone()
                if target is not None and target["parent_id"] is not None
                else None
            )
        if target is None or retry_parent is None or target["file_path"]:
            raise ValueError("The failed generated-file message was not found.")
        if retry_parent["content"] != query or retry_parent["skill"] != raw_skill:
            raise ValueError("The original query or skill no longer matches.")
        retry_failed_message_id = failed_message_id
        assistant_parent_id = str(retry_parent["id"])
        branch_messages = build_active_branch(chat_id, assistant_parent_id)
        skip_save_user = True
    model = resolve_chat_model(req)
    modes = get_chat_modes(req)
    temperature = req.get("temperature", 0.1)
    num_ctx = req.get("num_ctx", 4096)
    persona = req.get("persona", "")
    keep_alive = req.get("keep_alive", "5m")
    if (
        not isinstance(temperature, (int, float))
        or isinstance(temperature, bool)
        or (not 0 <= temperature <= 1)
    ):
        raise ValueError("Temperature must be between 0 and 1.")
    if not isinstance(num_ctx, int) or num_ctx not in {2048, 4096, 8192, 16384}:
        raise ValueError("Context window must be 2048, 4096, 8192, or 16384.")
    if not isinstance(persona, str):
        raise ValueError("Persona must be a string.")  # noqa: TRY004
    if keep_alive not in {"5m", "30m", "1h", "-1", "0"}:
        raise ValueError("Keep-alive must be 5m, 30m, 1h, -1, or 0.")
    tier, budget = budget_for_hardware(req.get("hardware"))
    logger.info("Chat request using hardware tier %s", tier)
    if branch_messages is None:
        request_messages = req.get("messages", [])
        if not isinstance(request_messages, list):
            raise ValueError("Chat messages must be a list.")
        request_user_index = next(
            (
                index
                for index in range(len(request_messages) - 1, -1, -1)
                if isinstance(request_messages[index], dict)
                and request_messages[index].get("role") == "user"
            ),
            None,
        )
        if request_user_index is None:
            raise ValueError("Chat request must include a user message.")
        user_message = request_messages[request_user_index]
        previous_message = next(
            (
                message
                for message in reversed(request_messages[:request_user_index])
                if isinstance(message, dict) and isinstance(message.get("id"), str)
            ),
            None,
        )
        active_leaf_id = (
            previous_message["id"] if previous_message is not None else None
        )
        try:
            messages = build_active_branch(chat_id, active_leaf_id)
        except Exception as e:  # noqa: BLE001
            logger.warning(
                "Could not build the requested active branch for chat %s: %s. Retrying from the latest message.",
                chat_id,
                e,
                exc_info=True,
            )
            messages = build_active_branch(chat_id, None)
        branch_positions = {
            message["id"]: index for index, message in enumerate(messages)
        }
        request_start_id = next(
            (
                message["id"]
                for message in request_messages[:request_user_index]
                if isinstance(message, dict) and message.get("id") in branch_positions
            ),
            None,
        )
        if request_start_id is not None:
            messages = messages[branch_positions[request_start_id] :]
        messages.append(user_message)
        user_parent_id = messages[-2]["id"] if len(messages) > 1 else None
    else:
        messages = branch_messages
    user_message = next(
        (message for message in reversed(messages) if message.get("role") == "user"),
        None,
    )
    if user_message is None or not isinstance(user_message.get("content"), str):
        raise ValueError("Chat request must include a user message.")
    user_message_content = user_message["content"]
    raw_skill = req.get("skill")
    if raw_skill is not None and raw_skill not in {"pdf", "word", "excel", "pptx"}:
        raise ValueError("The skill must be one of: pdf, word, excel, pptx.")
    skill = raw_skill if isinstance(raw_skill, str) else None
    raw_template_type = req.get("template_type")
    if raw_template_type is None and retry_parent is not None:
        raw_template_type = retry_parent["template_type"]
    template_type = (
        get_template_type(raw_template_type) if raw_template_type is not None else None
    )
    if template_type is not None and skill not in {"pdf", "word"}:
        raise ValueError("A memo template can only be selected for PDF or Word.")
    raw_template_id = req.get("template_id")
    template_id = (
        raw_template_id.strip()
        if isinstance(raw_template_id, str) and raw_template_id.strip()
        else None
    )
    settings = get_settings()
    web_fallback_enabled = settings.get("web_fallback_enabled", "true") == "true"
    cache_lookup_allowed = (
        settings.get("enable_semantic_cache", "true") == "true"
        and action == "chat"
        and (not user_message_content.lstrip().startswith("/"))
        and (not modes.get("web", False))
        and (skill is None)
        and (not req.get("attachments"))
        and (extract_weather_location(user_message_content, messages[-4:]) is None)
        and (extract_gbif_species(user_message_content) is None)
        and (
            not (
                web_fallback_enabled
                and classify_intent(user_message_content) in {"law", "plant"}
            )
        )
    )
    cached_data: dict[str, object] | None = None
    cache_embedding = None
    if cache_lookup_allowed:
        try:
            cached_payload_json, cache_embedding = find_cached_payload(
                user_message_content, send_response, req_id
            )
            if cached_payload_json is not None:
                try:
                    parsed_cache_payload = json.loads(cached_payload_json)
                except json.JSONDecodeError:
                    logger.warning(
                        "Ignoring invalid semantic-cache payload.", exc_info=True
                    )
                else:
                    if isinstance(parsed_cache_payload, dict) and isinstance(
                        parsed_cache_payload.get("content"), str
                    ):
                        cached_data = parsed_cache_payload
                    else:
                        logger.warning("Ignoring malformed semantic-cache payload.")
        except Exception:  # noqa: BLE001
            logger.exception("Could not check the semantic response cache.")
    return PreparedChat(
        chat_id=chat_id,
        skip_save_user=skip_save_user,
        user_parent_id=user_parent_id,
        assistant_parent_id=assistant_parent_id,
        model=model,
        modes=modes,
        temperature=temperature,
        num_ctx=num_ctx,
        persona=persona,
        keep_alive=keep_alive,
        budget=budget,
        messages=messages,
        user_message=user_message,
        user_message_content=user_message_content,
        skill=skill,
        template_type=template_type,
        template_id=template_id,
        cache_lookup_allowed=cache_lookup_allowed,
        cached_data=cached_data,
        cache_embedding=cache_embedding,
        retry_failed_message_id=retry_failed_message_id,
    )
