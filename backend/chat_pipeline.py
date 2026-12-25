"""Orchestrate one chat request through its routing and generation modules."""

import threading
import unicodedata
from typing import Any

import subconscious
from chat_attachments import handle_specialist_request
from chat_engine import ANSWER_OPTIONS, Emit, run_deep_think, stream_answer
from chat_intent import (
    classify_intent,
    handle_chat_command,
)
from chat_rag import build_chat_messages, prepare_chat_context
from chat_stream import WEB_EMPTY_PREFIX, has_internet
from source_dedup import align_law_designation, normalize_law_citations
from weather_request import maybe_weather_answer

DEFAULT_LAW_LIMIT = 8
__all__ = ["classify_intent", "has_internet", "maybe_weather_answer", "run_chat"]

# Answers that already say the library cannot determine the point are
# refusals in everything but wording. The product contract asks for the
# canonical "Not in the table." phrase so users can tell a refusal from an
# invented legal answer.
_LAW_REFUSAL_MARKERS = (
    "il n'est pas possible de determiner",
    "il n'est pas possible de préciser",
    "il n'est pas possible d",
    "ne contiennent aucune disposition",
    "ne contient aucune disposition",
    "aucune disposition ne",
    "aucune disposition du",
    "cannot determine",
    "not possible to determine",
    "je ne peux pas vous donner",
    "je ne peux pas determiner",
    "je ne peux pas preciser",
    "ne permet pas de determiner",
    "no provision in the provided",
    "not specified in the provided",
)


def _with_law_refusal_phrase(answer: str) -> str:
    """Prepend the canonical refusal wording to an implicit law refusal."""
    if not answer or answer.lstrip().casefold().startswith("not in the table"):
        return answer
    decomposed = unicodedata.normalize("NFD", answer.casefold())
    lowered = "".join(
        character
        for character in decomposed
        if unicodedata.category(character) != "Mn"
    )
    if any(marker in lowered for marker in _LAW_REFUSAL_MARKERS):
        return f"Not in the table. {answer.lstrip()}"
    return answer


def run_chat(
    model: str, question: str, messages: list[dict[str, Any]],
    modes: dict[str, bool], emit: Emit, req_id: Any,
    thinking_parts: list[str] | None = None,
    attachments: list[dict[str, object]] | None = None,
    document_chunks: list[str] | None = None,
    image_attachments: list[dict[str, Any]] | None = None,
    skill: str | None = None, max_law_articles: int = DEFAULT_LAW_LIMIT,
    max_plants: int | None = None, num_predict: int | None = None,
    extractive: bool = False, title: str = "Report",
    temperature: float = 0.1, num_ctx: int = 4096,
    persona: str = "", keep_alive: str = "5m",
    template_type: str | None = None, template_id: str | None = None,
    session_id: str | None = None,
) -> dict[str, Any]:
    """Run one chat turn and return the answer plus citation payloads."""
    subconscious.note_chat_activity()
    route = handle_chat_command(question, emit, req_id)
    if route.result is not None:
        return route.result
    question = route.question

    if thinking_parts is None:
        thinking_parts = []
    specialist_result = handle_specialist_request(
        model,
        question,
        messages,
        modes,
        emit,
        req_id,
        skill,
        attachments,
        document_chunks,
        image_attachments,
        title,
        template_type,
        template_id,
        session_id,
    )
    if specialist_result is not None:
        return specialist_result

    context = prepare_chat_context(
        question,
        model,
        modes,
        max_law_articles,
        max_plants,
        emit,
        req_id,
        force_plant_web_fallback=route.force_plant_web_fallback,
        extractive=extractive,
    )
    if context.early_result is not None:
        return context.early_result

    full_messages = build_chat_messages(context.system_prompt, messages, persona)
    prefix = (
        "This is an unverified web search. "
        if context.unverified_web
        else WEB_EMPTY_PREFIX if modes.get("web") and not context.web_results else ""
    )
    usage: dict[str, int] = {}
    answer_options = (
        {**ANSWER_OPTIONS, "temperature": temperature, "num_ctx": num_ctx, "num_predict": num_predict}
        if num_predict is not None
        else {"temperature": temperature, "num_ctx": num_ctx}
    )
    generation_options = {"temperature": temperature, "num_ctx": num_ctx}
    if modes.get("deep_think"):
        answer = run_deep_think(
            model=model,
            messages=full_messages,
            emit=emit,
            req_id=req_id,
            prefix=prefix,
            thinking_parts=thinking_parts,
            num_predict=num_predict,
            options=generation_options,
            keep_alive=keep_alive,
            usage=usage,
        )
    else:
        answer = stream_answer(
            model=model,
            messages=full_messages,
            think=modes.get("think", False),
            emit=emit,
            req_id=req_id,
            prefix=prefix,
            thinking_parts=thinking_parts,
            options=answer_options,
            keep_alive=keep_alive,
            usage=usage,
        )

    if context.intent == "law" and answer:
        # Present law numbers consistently ("Loi 12-90", not "Loi n° 12.90")
        # so citations match the canonical names used across the library.
        answer = normalize_law_citations(answer)
        answer = align_law_designation(answer, question)
        answer = _with_law_refusal_phrase(answer)

    if (
        context.intent == "general"
        and answer
        and answer.strip()
        and not modes.get("web")
        and not context.unverified_web
        and not (skill or attachments or image_attachments or document_chunks)
        and not route.command.startswith("/")
    ):
        threading.Thread(
            target=subconscious.distill_chat_qa,
            args=(question, answer),
            name="subconscious-distill",
            daemon=True,
        ).start()

    return {
        "answer": answer,
        "sources": [] if context.unverified_web else context.sources,
        "plant_data": context.plant_data,
        "site_data": None,
        "web_sources": context.web_sources,
        "intent": context.intent,
        "web_used": bool(context.web_results),
        "thinking": "".join(thinking_parts),
        "generated_file_path": None,
        "usage": usage,
        **({"unverified_web": True} if context.unverified_web else {}),
    }
