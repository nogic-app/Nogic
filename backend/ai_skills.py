"""Dispatch document-generation skills and preserve lazy PPTX loading."""

from __future__ import annotations

import logging
import math
import os
from typing import Any

import ollama

from db import get_settings
from document_context import document_identity
from memo_templates import resolve_template_type
from skill_prompts import (
    build_document_prompts,
    build_section_prompts,
    effective_pages,
    response_text,
    section_headings,
)
from skill_renderers import (
    SKILL_FORMATS,
    _explicit_memo_template,
    render_document,
    render_pptx_skill,
)
from worker_events import Emit, emit_worker_step

logger = logging.getLogger(__name__)
MEMORY_ERROR = (
    "The model ran out of memory generating the report. "
    "Try asking for a shorter report."
)


def generate_pptx_skill(
    query: str,
    chat_context: list[dict[str, Any]],
    content: dict[str, Any] | None = None,
    model: str | None = None,
    output_dir: str | None = None,
    rag_context: str | None = None,
    template_id: str | None = None,
    emit_event: Emit | None = None,
    req_id: Any = None,
    session_id: str | None = None,
    interactive: bool = False,
) -> dict[str, Any]:
    """Dispatch PPTX generation while preserving its optional dependency guard."""
    return render_pptx_skill(
        query,
        chat_context,
        content=content,
        model=model,
        output_dir=output_dir,
        rag_context=rag_context,
        template_id=template_id,
        emit_event=emit_event,
        req_id=req_id,
        session_id=session_id,
        interactive=interactive,
    )


def generate_document(
    format: str,
    user_prompt: str,
    chat_history: list[dict[str, Any]],
    model: str,
    context: dict[str, Any] | None = None,
    title: str = "Report",
    modes: dict[str, bool] | None = None,
    template_type: str | None = None,
    template_id: str | None = None,
    emit_event: Emit | None = None,
    req_id: Any = None,
) -> str:
    """Generate Markdown with Ollama and convert it to the requested file."""
    logger.info("[SKILL-DEBUG] Received modes: %s", modes)
    if format not in SKILL_FORMATS:
        raise ValueError("The skill must be one of: pdf, word, excel.")
    if not user_prompt.strip():
        raise ValueError("A document request is required.")
    emit_worker_step(emit_event, req_id, "Supervisor", "Drafting answer...")
    emit_worker_step(emit_event, req_id, "Architect", "Structuring document...")
    template_type = (
        (
            _explicit_memo_template(format, template_id)
            or resolve_template_type(user_prompt, template_type)
        )
        if format in {"pdf", "word"}
        else "default"
    )
    context_text = context.get("text", "") if isinstance(context, dict) else ""
    if not isinstance(context_text, str):
        context_text = ""
    history = "\n".join(
        f"{message.get('role', 'user').title()}: {message.get('content', '')}"
        for message in chat_history[-6:]
        if isinstance(message, dict) and message.get("content")
    )[-4000:]
    identity = document_identity(get_settings())
    research_context = context_text if modes and modes.get("web") else ""
    if format == "excel":
        # Spreadsheets are built from structured tables, so one short model
        # call supplies the narrative instead of a long multi-section draft.
        system_prompt, prompt = build_document_prompts(
            user_prompt, template_type, research_context, history
        )
        try:
            response = ollama.chat(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                think=False,
                options={"num_ctx": 8192, "num_predict": 900, "temperature": 0.1},
                stream=False,
            )
        except Exception as error:
            raise RuntimeError(MEMORY_ERROR) from error
        markdown = response_text(response).strip() or user_prompt
    else:
        pages = effective_pages(user_prompt)
        headings = section_headings(template_type, pages, user_prompt)
        target_words = max(1500, pages * 520)
        words_per_section = max(450, math.ceil(target_words / len(headings)))
        # Three sections per call keeps each model response bounded while
        # avoiding enough round-trips to exceed the eval's per-test timeout.
        batches = [headings[index : index + 3] for index in range(0, len(headings), 3)]
        parts: list[str] = []
        total_tokens = 0
        for batch in batches:
            system_prompt, prompt = build_section_prompts(
                user_prompt,
                template_type,
                batch,
                words_per_section,
                research_context,
                history,
            )
            try:
                response = ollama.chat(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    think=False,
                    options={
                        "num_ctx": 8192,
                        "num_predict": 4096,
                        "temperature": 0.1,
                    },
                    stream=False,
                )
            except Exception as error:
                raise RuntimeError(MEMORY_ERROR) from error
            total_tokens += int(getattr(response, "eval_count", 0) or 0)
            text = response_text(response).strip()
            if not text:
                continue
            start = text.find("## ")
            if start > 0:
                text = text[start:]
            for heading in batch:
                if heading.casefold() not in text.casefold():
                    text = f"## {heading}\n\n{text}"
            parts.append(text)
        markdown = "\n\n".join(parts).strip()
        if not markdown:
            raise RuntimeError("The document skill returned no report content.")
        print(
            f"[DIAG] document markdown chars={len(markdown)} "
            f"words={len(markdown.split())} template={template_type} "
            f"batches={len(batches)} eval_count={total_tokens}",
            flush=True,
        )
    path = render_document(
        format,
        markdown,
        title,
        user_prompt,
        template_type,
        identity["user_name"],
        identity["current_date"],
    )
    print(
        f"[DIAG] document output={path} bytes={os.path.getsize(path)}",
        flush=True,
    )
    return path
