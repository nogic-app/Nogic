"""Map-reduce and vision calls for attachment questions."""

import logging
from typing import Any

import ollama

from chat_engine import Emit, resolve_architect_model
from document_vision import (
    LOCAL_MODEL_FAILURE,
    scout_image_call,
    supervisor_supports_vision,
)
from document_worker import run_document_text_qa
from worker_events import emit_error_event, emit_worker_step

logger = logging.getLogger(__name__)

SUPERVISOR_ATTACHMENT_PROMPT = (
    "Answer the user's question using only the available attachment context. "
    "Do not invent details from files marked as unreadable. If some content "
    "could not be processed, state that limitation briefly and use the "
    "remaining readable context."
)


def _response_text(response: Any) -> str:
    message = (
        response.get("message")
        if hasattr(response, "get")
        else getattr(response, "message", None)
    )
    value = (
        message.get("content")
        if hasattr(message, "get")
        else getattr(message, "content", None)
    )
    return value if isinstance(value, str) else ""


def _supervisor_attachment_call(
    model: str,
    question: str,
    context: str,
    image_attachments: list[dict[str, Any]],
    emit: Emit,
    req_id: Any,
) -> str:
    user_message: dict[str, Any] = {
        "role": "user",
        "content": f"Question:\n{question}\n\nAttachment context:\n{context}",
    }
    if image_attachments:
        user_message["images"] = [
            image["data"]
            for image in image_attachments
            if isinstance(image.get("data"), str)
        ]
    try:
        response = ollama.chat(
            model=model,
            messages=[
                {"role": "system", "content": SUPERVISOR_ATTACHMENT_PROMPT},
                user_message,
            ],
            options={"num_predict": 1024, "temperature": 0.1},
            stream=False,
        )
    except Exception as error:
        logger.warning("Local model failed to process document attachments.", exc_info=True)
        emit_error_event(emit, req_id, error)
        return LOCAL_MODEL_FAILURE
    return _response_text(response).strip()


def run_document_qa(
    model: str,
    question: str,
    document_chunks: list[str],
    image_attachments: list[dict[str, Any]],
    emit: Emit,
    req_id: Any,
    scout_model: str | None = None,
    use_architect: bool = True,
    audio_context: str = "",
    has_pdf_attachment: bool = False,
) -> str:
    """Answer from attachments without truncating their extracted content."""
    notes: list[str] = []
    image_context: list[str] = []
    supervisor_images: list[dict[str, Any]] = []
    normalized_audio = audio_context.strip()

    architect_available = False
    architect_model: str | None = None
    if use_architect:
        try:
            architect_model = resolve_architect_model(model)
            architect_available = architect_model != model
        except Exception:
            logger.exception("Could not resolve the Architect model.")
            if has_pdf_attachment:
                notes.append(
                    "[System Note: The Architect could not read the attached "
                    "PDF due to its complexity.]"
                )
            else:
                notes.append(
                    "[System Note: The Architect could not read one of the "
                    "attached documents.]"
                )

    if architect_available and document_chunks:
        try:
            document_answer = run_document_text_qa(
                model,
                question,
                document_chunks,
                emit,
                req_id,
                use_architect=True,
                synthesize=False,
                resolved_model=architect_model,
            )
        except Exception:
            logger.exception("Architect failed to process an attachment.")
            architect_available = False
            if has_pdf_attachment:
                notes.append(
                    "[System Note: The Architect could not read the attached "
                    "PDF due to its complexity.]"
                )
            else:
                notes.append(
                    "[System Note: The Architect could not read one of the "
                    "attached documents.]"
                )
            document_answer = None
    elif use_architect and has_pdf_attachment and not document_chunks:
        notes.append(
            "[System Note: The Architect could not read the attached PDF due "
            "to its complexity.]"
        )
        document_answer = None
    else:
        document_answer = None

    if image_attachments:
        if scout_model:
            emit_worker_step(emit, req_id, "Scout", "Analyzing image...")
            try:
                description = scout_image_call(
                    scout_model,
                    question,
                    image_attachments,
                    emit,
                    req_id,
                )
                if description == LOCAL_MODEL_FAILURE:
                    return description
                if not description:
                    raise ValueError("Scout returned an empty image description.")
                image_context.append(f"Scout image analysis:\n{description}")
            except Exception:
                logger.exception("Scout failed to process an image attachment.")
                notes.append(
                    "[System Note: The Scout could not read the attached image "
                    "due to its complexity.]"
                )
                if supervisor_supports_vision(model):
                    supervisor_images = image_attachments
        else:
            if supervisor_supports_vision(model):
                supervisor_images = image_attachments
            else:
                notes.append(
                    "[System Note: The Supervisor cannot read the attached image.]"
                )

    if (
        use_architect
        and not architect_available
        and document_chunks
        and document_answer is None
    ):
        try:
            document_answer = run_document_text_qa(
                model,
                question,
                document_chunks,
                emit,
                req_id,
                use_architect=False,
                synthesize=False,
            )
        except Exception:
            logger.exception("Supervisor could not read document attachments.")
            notes.append(
                "[System Note: The Supervisor could not read one of the "
                "attached documents.]"
            )

    if not use_architect and not image_attachments:
        supervisor_chunks = list(document_chunks)
        if normalized_audio:
            supervisor_chunks.append(f"Audio transcription:\n{normalized_audio}")
        return run_document_text_qa(
            model,
            question,
            supervisor_chunks,
            emit,
            req_id,
            use_architect=False,
        )

    if (
        image_attachments
        and not document_answer
        and not document_chunks
        and not normalized_audio
        and not image_context
        and not supervisor_images
    ):
        return (
            "I couldn't read the attached image. Choose a vision-capable model "
            "or describe it in text."
        )

    fallback_context: list[str] = []
    if document_answer:
        worker_name = "Architect" if architect_available else "Supervisor"
        fallback_context.append(f"{worker_name} findings:\n{document_answer}")
    elif document_chunks:
        fallback_context.extend(document_chunks)
    fallback_context.extend(image_context)
    if normalized_audio:
        fallback_context.append(f"Audio transcription:\n{normalized_audio}")
    fallback_context.extend(notes)

    emit_worker_step(emit, req_id, "Supervisor", "Drafting answer...")
    try:
        answer = _supervisor_attachment_call(
            model,
            question,
            "\n\n".join(fallback_context) or "No readable attachment context.",
            supervisor_images,
            emit,
            req_id,
        )
    except Exception as error:
        logger.exception("Supervisor could not draft an answer from attachments.")
        emit_error_event(emit, req_id, error)
        return LOCAL_MODEL_FAILURE
    return answer or "I couldn't draft an answer from the attachments."
