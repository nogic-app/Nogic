from dispatch_runtime import (
    emit_error,
    generate_title_async,
    insert_cache_entry,
    json,
    logger,
    run_chat,
    save_message,
    sqlite3,
    sys,
    threading,
    uuid4,
)
from worker_context import clear_scratchpad


def run_chat_generation(
    req_id,
    send_response,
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
):
    send_response({"type": "chat_start", "id": req_id})
    thinking_parts: list[str] = []
    result = {
        "answer": "",
        "sources": [],
        "plant_data": [],
        "site_data": None,
        "web_sources": [],
        "thinking": "",
        "generated_template_type": template_type,
    }
    persisted_message_id = None
    generation_succeeded = False
    try:
        print(
            f"DEBUG: Triggering generation with messages: {[m['role'] for m in messages]}",
            file=sys.stderr,
            flush=True,
        )
        result = run_chat(
            model=model,
            question=prompt_content,
            messages=[
                {
                    **message,
                    "content": prompt_content
                    if message is user_message
                    else message.get("content", ""),
                }
                for message in messages
            ],
            modes=modes,
            attachments=saved_attachments,
            document_chunks=document_chunks,
            image_attachments=image_attachments,
            emit=send_response,
            req_id=req_id,
            thinking_parts=thinking_parts,
            skill=skill,
            template_type=template_type,
            template_id=template_id,
            max_law_articles=budget["max_law_articles"],
            max_plants=budget["max_plants"],
            num_predict=budget["num_predict"],
            extractive=budget["extractive"],
            title=chat_title,
            temperature=float(temperature),
            num_ctx=num_ctx,
            persona=persona,
            keep_alive=keep_alive,
            session_id=chat_id,
        )
        generation_succeeded = True
    except Exception as error:  # noqa: BLE001
        payload = emit_error(
            req_id,
            error,
            send_response,
            generation_error=True,
        )
        if not result["answer"]:
            result["answer"] = str(payload["message"])
    finally:
        result["thinking"] = result.get("thinking") or "".join(thinking_parts)
        try:
            persisted_message_id = uuid4().hex
            save_message(
                chat_id,
                "assistant",
                result["answer"],
                result["sources"],
                result["plant_data"],
                result.get("site_data"),
                thinking=result["thinking"],
                file_path=result.get("generated_file_path"),
                web_sources=result.get("web_sources", []),
                file_size=result.get("generated_file_size"),
                file_type=result.get("generated_file_type"),
                template_type=result.get("generated_template_type"),
                unverified_web=result.get("unverified_web") is True,
                weather_data=result.get("weather_data"),
                weather_location=result.get("weather_location"),
                message_id=persisted_message_id,
                parent_id=assistant_parent_id,
            )
        except Exception:  # noqa: BLE001
            persisted_message_id = None
            logger.exception("Failed to save the assistant message.")
        if (
            generation_succeeded
            and persisted_message_id is not None
            and cache_lookup_allowed
            and (result.get("unverified_web") is not True)
            and result["answer"].strip()
        ):
            try:
                if cache_embedding is not None:
                    cache_payload = {
                        "content": result["answer"],
                        "sources": result["sources"],
                        "plant_data": result["plant_data"],
                        "site_data": result.get("site_data"),
                        "thinking": result["thinking"],
                    }
                    insert_cache_entry(
                        uuid4().hex,
                        user_message_content,
                        cache_embedding,
                        json.dumps(cache_payload),
                    )
            except Exception:  # noqa: BLE001
                logger.exception(
                    "Could not save the successful answer to semantic cache."
                )
        send_response(
            {
                "type": "chat_done",
                "id": req_id,
                "message_id": persisted_message_id,
                "content": result["answer"],
                "thinking": result["thinking"],
                "sources": result["sources"],
                "plant_data": result["plant_data"],
                "site_data": result.get("site_data"),
                "weather_data": result.get("weather_data"),
                "weather_location": result.get("weather_location"),
                "web_sources": result.get("web_sources", []),
                "attachments": saved_attachments,
                "file_path": result.get("generated_file_path"),
                "file_size": result.get("generated_file_size"),
                "file_type": result.get("generated_file_type"),
                "template_type": result.get("generated_template_type"),
                "cached": False,
                **(
                    {"usage": result["usage"]}
                    if result.get("usage") is not None
                    else {}
                ),
                **(
                    {"unverified_web": True}
                    if result.get("unverified_web") is True
                    else {}
                ),
                **(
                    {"success": result["success"]}
                    if isinstance(result.get("success"), bool)
                    else {}
                ),
            }
        )
        try:
            clear_scratchpad(chat_id)
        except sqlite3.Error:
            logger.exception(
                "Could not clear the worker scratchpad for chat %s.", chat_id
            )
        if should_generate_title:
            threading.Thread(
                target=generate_title_async,
                args=(chat_id, user_message_content, model, keep_alive),
                daemon=True,
            ).start()
