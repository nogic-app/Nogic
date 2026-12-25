from collections.abc import Callable

from dispatch_runtime import (
    Path,
    base64,
    binascii,
    export_chat_docx,
    export_chat_excel,
    export_chat_pdf,
    get_template_type,
    tempfile,
)


def handle_documents(
    action: object,
    req: dict[str, object],
    send_response: Callable[[dict[str, object]], None],
) -> bool:
    if not isinstance(action, str):
        return False
    req_id = req.get("id")
    if action in ("export_pdf", "export_word"):
        chat_id = req.get("chat_id")
        if not isinstance(chat_id, str) or not chat_id.strip():
            raise ValueError("The chat_id must be a non-empty string.")
        template_type = get_template_type(req.get("template_type"))
        map_image = req.get("map_image")
        map_capture_path = None
        if map_image is not None:
            if not isinstance(map_image, str) or not map_image.startswith(
                "data:image/"
            ):
                raise ValueError("The map_image must be a base64 image data URL.")
            try:
                encoded = map_image.split(",", 1)[1]
                image_bytes = base64.b64decode(encoded, validate=True)
            except (IndexError, ValueError, binascii.Error) as error:
                raise ValueError("The map_image is not valid base64.") from error
            if not image_bytes:
                raise ValueError("The map_image is empty.")
            map_capture_path = str(Path(tempfile.gettempdir()) / "map_capture.jpg")
            Path(map_capture_path).write_bytes(image_bytes)
        try:
            file_path = (
                export_chat_pdf(
                    chat_id,
                    map_image_path=map_capture_path,
                    template_type=template_type,
                )
                if action == "export_pdf"
                else export_chat_docx(
                    chat_id,
                    map_image_path=map_capture_path,
                    template_type=template_type,
                )
            )
        finally:
            if map_capture_path:
                Path(map_capture_path).unlink(missing_ok=True)
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": {
                    "success": True,
                    "chat_id": chat_id,
                    "format": "pdf" if action == "export_pdf" else "word",
                    "template_type": template_type,
                    "file_path": file_path,
                },
            }
        )
        return True

    if action == "generate_report":
        chat_id = req.get("chat_id")
        fmt = req.get("format")
        if not isinstance(chat_id, str) or not chat_id.strip():
            raise ValueError("The chat_id must be a non-empty string.")
        if fmt not in ("pdf", "word", "excel"):
            raise ValueError("The format must be one of: pdf, word, excel.")
        template_type = get_template_type(req.get("template_type"))
        if fmt == "pdf":
            file_path = export_chat_pdf(chat_id, template_type=template_type)
        elif fmt == "word":
            file_path = export_chat_docx(chat_id, template_type=template_type)
        else:
            file_path = export_chat_excel(chat_id)
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": {
                    "success": True,
                    "chat_id": chat_id,
                    "format": fmt,
                    "template_type": template_type,
                    "file_path": file_path,
                },
            }
        )
        return True

    return False
