from db_chats import delete_message_branch
from collections.abc import Callable

from dispatch_admin import memory_files_directory
from dispatch_chat_context import prepare_chat_request
from dispatch_chat_generation import run_chat_generation
from dispatch_runtime import (
    auto_save_prompt_if_needed,
    clear_chat_context,
    emit_error,
    generate_title_async,
    get_connection,
    get_messages,
    get_settings,
    logger,
    persist_chat,
    process_attachments,
    save_message,
    sqlite3,
    sys,
    threading,
    uuid4,
)
from worker_context import clear_scratchpad


def _run_chat_generation_in_background(req_id, send_response, generation_args):
    try:
        run_chat_generation(req_id, send_response, *generation_args)
    except Exception as error:  # noqa: BLE001
        emit_error(req_id, error, send_response, generation_error=True)


def handle_chat_request(
    action: object,
    req: dict[str, object],
    send_response: Callable[[dict[str, object]], None],
) -> bool:
    if not isinstance(action, str):
        return False
    req_id = req.get("id")
    if action == "create_chat":
        project_id = req.get("project_id")
        if project_id is not None:
            if not isinstance(project_id, str) or not project_id.strip():
                raise ValueError("The project_id must be a non-empty string or null.")
            with get_connection() as conn:
                project = conn.execute(
                    "SELECT id FROM projects WHERE id = ?", (project_id,)
                ).fetchone()
            if project is None:
                raise ValueError("The requested project was not found.")
        chat = persist_chat(project_id, "New Chat")
        send_response({"type": "response", "id": req_id, "data": chat})
        return True
    if action == "get_history":
        chat_id = req.get("chat_id", "chat_1")
        if not isinstance(chat_id, str):
            raise ValueError("The chat_id must be a string.")
        send_response({"type": "response", "id": req_id, "data": get_messages(chat_id)})
        return True
    if action == "clear_context":
        chat_id = req.get("chat_id")
        if not isinstance(chat_id, str) or not chat_id.strip():
            raise ValueError("The chat_id must be a non-empty string.")
        if not clear_chat_context(chat_id):
            raise ValueError("The requested chat no longer exists.")
        send_response({"type": "response", "id": req_id, "data": True})
        return True
    if action in {
        "chat",
        "edit_message_and_regenerate",
        "regenerate_message",
        "retry_failed_message",
    }:
        prepared = prepare_chat_request(action, req, req_id, send_response)
        if prepared is None:
            return True
        chat_id = prepared.chat_id
        skip_save_user = prepared.skip_save_user
        user_parent_id = prepared.user_parent_id
        assistant_parent_id = prepared.assistant_parent_id
        model = prepared.model
        modes = prepared.modes
        temperature = prepared.temperature
        num_ctx = prepared.num_ctx
        persona = prepared.persona
        keep_alive = prepared.keep_alive
        budget = prepared.budget
        messages = prepared.messages
        user_message = prepared.user_message
        user_message_content = prepared.user_message_content
        skill = prepared.skill
        template_type = prepared.template_type
        template_id = prepared.template_id
        cache_lookup_allowed = prepared.cache_lookup_allowed
        cached_data = prepared.cached_data
        cache_embedding = prepared.cache_embedding
        saved_attachments, document_chunks, image_attachments = process_attachments(
            req.get("attachments"), memory_files_directory()
        )
        prompt_content = user_message_content
        with get_connection() as conn:
            chat = conn.execute(
                "SELECT title FROM chats WHERE id = ?", (chat_id,)
            ).fetchone()
            if chat is None:
                raise ValueError(
                    "The requested chat no longer exists. Start a new chat."
                )
            chat_title = str(chat["title"])
            should_generate_title = chat["title"] == "New Chat"
        if not skip_save_user:
            assistant_parent_id = save_message(
                chat_id,
                "user",
                user_message_content,
                attachments=saved_attachments,
                skill=skill,
                template_type=template_type,
                message_id=req.get("user_message_id")
                if isinstance(req.get("user_message_id"), str)
                else None,
                parent_id=user_parent_id,
            )
            if cached_data is not None:
                cached_content = cached_data["content"]
                cached_sources = cached_data.get("sources", [])
                cached_plant_data = cached_data.get("plant_data", [])
                cached_site_data = cached_data.get("site_data")
                cached_thinking = cached_data.get("thinking", "")
                persisted_cache_message_id = uuid4().hex
                try:
                    save_message(
                        chat_id,
                        "assistant",
                        cached_content,
                        cached_sources,
                        cached_plant_data,
                        cached_site_data,
                        thinking=cached_thinking,
                        message_id=persisted_cache_message_id,
                        parent_id=assistant_parent_id,
                        cached=True,
                    )
                except Exception:  # noqa: BLE001
                    persisted_cache_message_id = None
                    logger.exception("Failed to save the cached assistant message.")
                send_response({"type": "chat_start", "id": req_id})
                send_response(
                    {"type": "chat_chunk", "id": req_id, "content": cached_content}
                )
                send_response(
                    {
                        "type": "chat_done",
                        "id": req_id,
                        "message_id": persisted_cache_message_id,
                        "content": cached_content,
                        "thinking": cached_thinking,
                        "sources": cached_sources,
                        "plant_data": cached_plant_data,
                        "site_data": cached_site_data,
                        "web_sources": [],
                        "attachments": [],
                        "cached": True,
                    }
                )
                try:
                    clear_scratchpad(chat_id)
                except sqlite3.Error:
                    logger.exception(
                        "Could not clear the worker scratchpad for chat %s.",
                        chat_id,
                    )
                if should_generate_title:
                    threading.Thread(
                        target=generate_title_async,
                        args=(chat_id, user_message_content, model, keep_alive),
                        daemon=True,
                    ).start()
                return True
            try:
                settings = get_settings()
                auto_save = settings.get("auto_save_prompts", "true") == "true"
                semantic_auto_save = (
                    settings.get("semantic_auto_save", "true") == "true"
                )
                print(
                    f"DEBUG SEMANTIC: auto_save={auto_save}, semantic={semantic_auto_save}",
                    file=sys.stderr,
                    flush=True,
                )
                auto_save_prompt_if_needed(
                    user_message_content,
                    auto_save=auto_save,
                    semantic_auto_save=semantic_auto_save,
                    emit_event=send_response,
                    req_id=req_id,
                )
            except sqlite3.Error:
                logger.exception("Could not auto-save a frequent prompt.")
        if prepared.retry_failed_message_id is not None:
            delete_message_branch(chat_id, prepared.retry_failed_message_id)
        generation_args = (
            chat_id,
            messages,
            model,
            prompt_content,
            modes,
            saved_attachments,
            document_chunks,
            image_attachments,
            skill,
            template_type,
            template_id,
            budget,
            temperature,
            num_ctx,
            persona,
            keep_alive,
            assistant_parent_id,
            user_message_content,
            user_message,
            chat_title,
            should_generate_title,
            cache_lookup_allowed,
            cache_embedding,
        )
        threading.Thread(
            target=_run_chat_generation_in_background,
            args=(req_id, send_response, generation_args),
            name=f"chat-generation-{req_id}",
            daemon=True,
        ).start()
        return True
    return False
