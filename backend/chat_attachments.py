"""Dispatch document, image, and audio work for chat requests."""

import os
from typing import Any

from ai_skills import generate_document, generate_pptx_skill
from chat_intent import (
    SKILL_INSTRUCTION,
    requires_skill_instruction,
    selected_memo_template,
)
from chat_stream import emit_chat_chunk, emit_chat_step, empty_chat_response
from document_processor import has_text_attachments
from document_qa import run_document_qa
from document_vision import resolve_scout_model
from scribe import transcribe_attachments
from weather_request import maybe_weather_answer
from web_search import search_web, web_sources_from_results
from worker_events import Emit


def handle_specialist_request(
    model: str,
    question: str,
    messages: list[dict[str, Any]],
    modes: dict[str, bool],
    emit: Emit,
    req_id: Any,
    skill: str | None,
    attachments: list[dict[str, object]] | None,
    document_chunks: list[str] | None,
    image_attachments: list[dict[str, Any]] | None,
    title: str,
    template_type: str | None,
    template_id: str | None,
    session_id: str | None = None,
) -> dict[str, Any] | None:
    if skill is None and not attachments and not image_attachments:
        weather_history = messages
        if (
            messages
            and messages[-1].get("role") == "user"
            and messages[-1].get("content") == question
        ):
            weather_history = messages[:-1]
        weather_answer = maybe_weather_answer(
            question, emit, req_id, weather_history[-3:]
        )
        if weather_answer is not None:
            return weather_answer

    skill_result = handle_skill_request(
        skill,
        question,
        messages,
        model,
        modes,
        emit,
        req_id,
        title,
        template_type,
        template_id,
        session_id,
    )
    if skill_result is not None:
        return skill_result
    if requires_skill_instruction(question):
        emit_chat_chunk(emit, req_id, SKILL_INSTRUCTION)
        return empty_chat_response(
            SKILL_INSTRUCTION, "skill_instruction", include_file_path=True
        )
    return handle_attachments(
        model,
        question,
        attachments,
        document_chunks,
        image_attachments,
        emit,
        req_id,
    )


def handle_skill_request(
    skill: str | None,
    question: str,
    messages: list[dict[str, Any]],
    model: str,
    modes: dict[str, bool],
    emit: Emit,
    req_id: Any,
    title: str,
    template_type: str | None,
    template_id: str | None,
    session_id: str | None = None,
) -> dict[str, Any] | None:
    if skill is None:
        return None
    if skill not in {"pdf", "word", "excel", "pptx"}:
        raise ValueError("The skill must be one of: pdf, word, excel, pptx.")

    selected_template = (
        selected_memo_template(question, skill, template_type, template_id)
        if skill in {"pdf", "word"}
        else None
    )
    web_results: list[dict[str, Any]] = []
    web_sources: list[dict[str, str]] = []
    try:
        emit_chat_step(emit, req_id, "Generating your document...")
        if modes.get("web"):
            emit_chat_step(emit, req_id, "searching web")
            web_results = search_web(question, max_results=3)
            emit_chat_step(emit, req_id, "checking results")
        web_sources = web_sources_from_results(web_results or [])
        context_text = "\n\n".join(
            f"{result.get('title', '')}\n{result.get('snippet', '')}\n"
            f"{result.get('url', '')}"
            for result in web_results
        )
        context = {"text": context_text} if context_text else None
        if skill == "pptx":
            pptx_result = generate_pptx_skill(
                question,
                messages,
                model=model,
                template_id=template_id,
                emit_event=emit,
                req_id=req_id,
                session_id=session_id,
                interactive=True,
            )
            if pptx_result.get("success") is not True:
                answer = str(
                    pptx_result.get(
                        "error",
                        "PPTX generation could not be completed.",
                    )
                )
                emit_chat_chunk(emit, req_id, answer)
                return {
                    "answer": answer,
                    "sources": [],
                    "plant_data": [],
                    "site_data": None,
                    "intent": "skill",
                    "web_used": bool(web_results),
                    "web_sources": web_sources,
                    "thinking": "",
                    "generated_file_path": None,
                    "generated_file_size": None,
                    "generated_file_type": None,
                    "generated_template_type": None,
                    "success": False,
                }
            file_path = pptx_result["file_path"]
            selected_template = pptx_result["template_id"]
        else:
            file_path = generate_document(
                skill,
                question,
                messages,
                model,
                context,
                title,
                modes=modes,
                template_type=selected_template,
                template_id=template_id,
                emit_event=emit,
                req_id=req_id,
            )
    except RuntimeError as error:
        answer = str(error)
        emit_chat_chunk(emit, req_id, answer)
        return {
            "answer": answer,
            "sources": [],
            "plant_data": [],
            "site_data": None,
            "intent": "skill",
            "web_used": bool(web_results),
            "web_sources": web_sources,
            "thinking": "",
            "generated_file_path": None,
            "generated_file_size": None,
            "generated_file_type": None,
            "generated_template_type": selected_template,
        }

    file_size = os.path.getsize(file_path)
    answer = (
        f"Created your {skill.upper() if skill != 'word' else 'Word'} "
        "document."
    )
    emit_chat_chunk(emit, req_id, answer)
    file_types = {"pdf": "PDF", "word": "DOCX", "excel": "XLSX", "pptx": "PPTX"}
    return {
        "answer": answer,
        "sources": [],
        "plant_data": [],
        "site_data": None,
        "intent": "skill",
        "web_used": bool(web_results),
        "web_sources": web_sources,
        "thinking": "",
        "generated_file_path": file_path,
        "generated_file_size": file_size,
        "generated_file_type": file_types[skill],
        "generated_template_type": selected_template,
        **({"success": True} if skill == "pptx" else {}),
    }


def handle_attachments(
    model: str,
    question: str,
    attachments: list[dict[str, object]] | None,
    document_chunks: list[str] | None,
    image_attachments: list[dict[str, Any]] | None,
    emit: Emit,
    req_id: Any,
) -> dict[str, Any] | None:
    scout_model = resolve_scout_model() if image_attachments else None
    audio_transcript, transcription_error = transcribe_attachments(
        attachments or [],
        emit,
        req_id,
    )
    if transcription_error:
        emit_chat_chunk(emit, req_id, transcription_error)
        return empty_chat_response(
            transcription_error, "document", include_file_path=True
        )
    if not attachments:
        return None

    has_pdf_attachment = any(
        isinstance(attachment.get("type"), str)
        and attachment["type"].casefold() == "pdf"
        for attachment in attachments
    )
    answer = run_document_qa(
        model,
        question,
        document_chunks or [],
        image_attachments or [],
        emit,
        req_id,
        scout_model=scout_model,
        use_architect=has_text_attachments(attachments),
        audio_context=audio_transcript or "",
        has_pdf_attachment=has_pdf_attachment,
    )
    emit_chat_chunk(emit, req_id, answer)
    return empty_chat_response(answer, "document", include_file_path=True)
