from collections.abc import Callable

from dispatch_chat_request import handle_chat_request
from dispatch_documents import handle_documents

_CHAT_ACTIONS = {
    "chat",
    "edit_message_and_regenerate",
    "regenerate_message",
    "retry_failed_message",
    "create_chat",
    "get_history",
    "clear_context",
}
_DOCUMENT_ACTIONS = {"export_pdf", "export_word", "generate_report"}


def handle_chat(
    action: object,
    req: dict[str, object],
    send_response: Callable[[dict[str, object]], None],
) -> bool:
    if not isinstance(action, str):
        return False
    if action == "respond_pptx_image":
        from pptx_skill import respond_pptx_image

        generation_id = req.get("generation_id")
        response = req.get("response")
        image_path = req.get("image_path")
        source_url = req.get("source_url", "")
        if not isinstance(generation_id, str) or not generation_id.strip():
            raise ValueError("The generation_id must be a non-empty string.")
        if not isinstance(response, str):
            raise ValueError("The response must be attach or skip.")
        if image_path is not None and not isinstance(image_path, str):
            raise ValueError("The image_path must be a string.")
        if not isinstance(source_url, str):
            raise ValueError("The source_url must be a string.")
        success = respond_pptx_image(
            generation_id,
            response,
            image_path=image_path,
            source_url=source_url,
        )
        send_response(
            {"type": "response", "id": req.get("id"), "data": {"success": success}}
        )
        return True
    if action in _CHAT_ACTIONS:
        return handle_chat_request(action, req, send_response)
    if action in _DOCUMENT_ACTIONS:
        return handle_documents(action, req, send_response)
    return False
