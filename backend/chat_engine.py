"""The DeepThink multi-pass loop and Architect model selection.

Streaming lives in `chat_streaming.py` and title generation in
`chat_titles.py`; both public names are re-exported here.
"""

import sys
from typing import Any

from chat_streaming import (
    ANSWER_OPTIONS,
    CRASH_NOTICE,
    _emit_step,
    _stream_call,
    stream_answer,
)
from chat_titles import generate_title_async
from db import get_settings
from ollama_errors import ollama_generation_error_payload
from deep_think_prompts import (
    CRITIQUE_INSTRUCTION,
    DRAFT_INSTRUCTION,
    PLAN_INSTRUCTION,
    REVISE_INSTRUCTION,
)
from worker_events import Emit
from worker_models import resolve_installed_model

__all__ = [
    "ANSWER_OPTIONS",
    "Emit",
    "generate_title_async",
    "resolve_architect_model",
    "run_deep_think",
    "stream_answer",
]

DEEP_THINK_OPTIONS = {"num_predict": 2048, "temperature": 0.2}
MAX_HELPER_CHARS = 2000


def resolve_architect_model(supervisor_model: str) -> str:
    """Use the configured Architect only when routing is enabled and installed."""
    settings = get_settings()
    if settings.get("enable_worker_routing", "true") != "true":
        _log_worker_route("worker routing is disabled; using the Supervisor model.")
        return supervisor_model

    configured_model = settings.get("worker_architect_model", "qwen2.5-coder:7b")
    if not isinstance(configured_model, str) or not configured_model.strip():
        _log_worker_route("Architect model is not configured; using the Supervisor model.")
        return supervisor_model
    configured_model = configured_model.strip()
    try:
        return resolve_installed_model(
            "Architect",
            configured_model,
            [
                "qwen2.5-coder:7b",
                "qwen2.5-coder:1.5b",
                supervisor_model,
            ],
        )
    except RuntimeError:
        _log_worker_route(
            f"Architect model is unavailable; using Supervisor model "
            f"{supervisor_model}."
        )
        return supervisor_model


def _log_worker_route(message: str) -> None:
    print(f"Worker routing: {message}", file=sys.stderr, flush=True)


def _log(message: str) -> None:
    print(f"DeepThink: {message}", file=sys.stderr, flush=True)


def _complete(
    model: str,
    system_prompt: str,
    conversation: list[dict[str, Any]],
    instruction: str,
    emit: Emit,
    req_id: Any,
    think: bool = True,
    thinking_parts: list[str] | None = None,
    options: dict[str, Any] | None = None,
    keep_alive: str = "5m",
    usage: dict[str, int] | None = None,
    error_sink: list[Exception] | None = None,
) -> str:
    """Run one streamed helper pass; failure leaves an empty result.

    Each pass streams its reasoning into the Reasoning panel. If a
    `think=True` pass dies from memory pressure, retry once without
    reasoning so the DeepThink loop can still produce an answer.
    """
    attempts = [True, False] if think else [False]
    for attempt_think in attempts:
        parts: list[str] = []
        try:
            _stream_call(
                model,
                [
                    {"role": "system", "content": system_prompt},
                    *conversation,
                    {"role": "user", "content": instruction},
                ],
                attempt_think,
                {**DEEP_THINK_OPTIONS, **(options or {})},
                emit,
                req_id,
                parts,
                thinking_parts,
                # Plan/draft/critique text is scratch work, not the answer.
                emit_text=False,
                keep_alive=keep_alive,
                usage=None,
            )
            return "".join(parts).strip()
        except Exception as error:
            _log(f"helper pass failed (think={attempt_think}): {error}")
            if error_sink is not None:
                error_sink.append(error)
    return ""


def _clip(text: str) -> str:
    return text[:MAX_HELPER_CHARS]


def run_deep_think(
    model: str,
    messages: list[dict[str, Any]],
    emit: Emit,
    req_id: Any,
    prefix: str = "",
    thinking_parts: list[str] | None = None,
    num_predict: int | None = None,
    options: dict[str, Any] | None = None,
    keep_alive: str = "5m",
    usage: dict[str, int] | None = None,
) -> str:
    """Plan -> Draft -> Critique -> Revise, streaming every step.

    All four passes ask for reasoning and get a 2,048-token budget so the
    model can finish thinking and still write the answer. Each one falls
    back to `think=False` automatically when Ollama runs out of memory.
    The loop is defensive: a Revise pass that produces no text returns the
    draft, and an unexpected error still leaves the caller able to emit
    `chat_done`.
    """
    if not messages or messages[0].get("role") != "system":
        raise ValueError("DeepThink needs a system prompt as the first message.")

    system_prompt = messages[0]["content"]
    conversation = messages[1:]

    plan = ""
    draft = ""
    critique = ""
    answer = ""
    generation_errors: list[Exception] = []
    try:
        _emit_step(emit, req_id, "planning")
        plan = _complete(
            model,
            system_prompt,
            conversation,
            PLAN_INSTRUCTION,
            emit,
            req_id,
            thinking_parts=thinking_parts,
            options=options,
            keep_alive=keep_alive,
            error_sink=generation_errors,
        )

        _emit_step(emit, req_id, "drafting")
        draft = _complete(
            model,
            system_prompt,
            conversation,
            DRAFT_INSTRUCTION.format(plan=_clip(plan) or "No plan produced."),
            emit,
            req_id,
            thinking_parts=thinking_parts,
            options=options,
            keep_alive=keep_alive,
            error_sink=generation_errors,
        )

        _emit_step(emit, req_id, "critiquing")
        critique = _complete(
            model,
            system_prompt,
            conversation,
            CRITIQUE_INSTRUCTION.format(
                plan=_clip(plan) or "No plan produced.",
                draft=_clip(draft) or "No draft produced.",
            ),
            emit,
            req_id,
            thinking_parts=thinking_parts,
            options=options,
            keep_alive=keep_alive,
            error_sink=generation_errors,
        )

        _emit_step(emit, req_id, "revising")
        revise_messages = [
            *messages,
            {
                "role": "user",
                "content": REVISE_INSTRUCTION.format(
                    plan=_clip(plan) or "No plan produced.",
                    draft=_clip(draft) or "No draft produced.",
                    critique=_clip(critique) or "No critique produced.",
                ),
            },
        ]
        final_options = (
            {**DEEP_THINK_OPTIONS, **(options or {}), "num_predict": num_predict}
            if num_predict is not None
            else {**DEEP_THINK_OPTIONS, **(options or {})}
        )
        answer = stream_answer(
            model=model,
            messages=revise_messages,
            think=True,
            emit=emit,
            req_id=req_id,
            prefix=prefix,
            thinking_parts=thinking_parts,
            options=final_options,
            keep_alive=keep_alive,
            usage=usage,
            # The draft is a better fallback than a crash notice.
            emit_notice=False,
            error_sink=generation_errors,
        )
    except Exception as error:
        _log(f"pass failed: {error}")
        generation_errors.append(error)

    # A failed or empty Revise pass must not leave an empty bubble. Ignore the
    # deterministic prefix when deciding whether the model produced anything.
    visible = answer[len(prefix):] if prefix and answer.startswith(prefix) else answer
    if not visible.strip():
        if draft:
            _log("revise produced no answer; streaming the draft")
            if prefix and not answer.startswith(prefix):
                emit({"type": "chat_chunk", "id": req_id, "content": prefix})
            emit({"type": "chat_chunk", "id": req_id, "content": draft})
            answer = f"{prefix}{draft}"
        else:
            if prefix and not answer.startswith(prefix):
                emit({"type": "chat_chunk", "id": req_id, "content": prefix})
            if generation_errors:
                error_payload = ollama_generation_error_payload(generation_errors[-1])
                error_message = str(error_payload["message"])
                emit({"type": "chat_chunk", "id": req_id, "content": error_message})
                emit({
                    "type": "error",
                    "id": req_id,
                    "error": error_message,
                    "payload": error_payload,
                })
                answer = f"{prefix}{error_message}"
            else:
                emit({"type": "chat_chunk", "id": req_id, "content": CRASH_NOTICE})
                answer = f"{prefix}{CRASH_NOTICE}"
    return answer
