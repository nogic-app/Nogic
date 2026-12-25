"""One Ollama streaming call, including reasoning chunks and usage totals."""

import sys
from typing import Any

import ollama

from ollama_errors import ollama_generation_error_payload
from worker_events import Emit, emit_worker_step

ANSWER_OPTIONS = {"num_predict": 1024, "temperature": 0.1}
# DeepThink passes must fit both the reasoning stream and the visible text.
# With think=True, a 512/1024 budget was consumed before the answer started.
CRASH_NOTICE = "\n[Model crashed due to memory limits. Try switching to Fast mode.]"


def _log(message: str) -> None:
    print(f"DeepThink: {message}", file=sys.stderr, flush=True)


def _message_field(message: Any, name: str) -> str:
    """Read a field from an Ollama Message object or a plain dict."""
    if hasattr(message, "get"):
        value = message.get(name)
    else:
        value = getattr(message, name, None)
    return value if isinstance(value, str) else ""


def _usage_field(chunk: Any, name: str) -> int | None:
    value = chunk.get(name) if hasattr(chunk, "get") else getattr(chunk, name, None)
    return value if isinstance(value, int) and value >= 0 else None


def _emit_step(emit: Emit, req_id: Any, label: str) -> None:
    emit({"type": "chat_step", "id": req_id, "step": label})


def _emit_thinking(emit: Emit, req_id: Any, content: str) -> None:
    emit({"type": "chat_thinking_chunk", "id": req_id, "content": content})


def _stream_call(
    model: str,
    messages: list[dict[str, Any]],
    think: bool,
    options: dict[str, Any],
    emit: Emit,
    req_id: Any,
    parts: list[str],
    thinking_parts: list[str] | None = None,
    emit_text: bool = True,
    keep_alive: str = "5m",
    usage: dict[str, int] | None = None,
) -> None:
    """Stream one Ollama call, forwarding reasoning and answer text.

    Text is emitted as `chat_chunk` (unless this is a DeepThink helper pass)
    and appended to `parts` as it arrives, so a mid-stream failure keeps
    whatever the user already saw. Reasoning is appended to `thinking_parts`
    when the caller needs it for persistence.
    """
    emit_worker_step(emit, req_id, "Supervisor", "Thinking...")
    stream = ollama.chat(
        model=model,
        messages=messages,
        think=think,
        options=options,
        keep_alive=keep_alive,
        stream=True,
    )
    for chunk in stream:
        if usage is not None:
            prompt_tokens = _usage_field(chunk, "prompt_eval_count")
            completion_tokens = _usage_field(chunk, "eval_count")
            if prompt_tokens is not None:
                usage["prompt_tokens"] = prompt_tokens
            if completion_tokens is not None:
                usage["completion_tokens"] = completion_tokens
        message = chunk["message"]
        thinking = _message_field(message, "thinking")
        if thinking:
            _emit_thinking(emit, req_id, thinking)
            if thinking_parts is not None:
                thinking_parts.append(thinking)
        text = _message_field(message, "content")
        if text:
            if emit_text:
                emit({"type": "chat_chunk", "id": req_id, "content": text})
            parts.append(text)


def stream_answer(
    model: str,
    messages: list[dict[str, Any]],
    think: bool,
    emit: Emit,
    req_id: Any,
    prefix: str = "",
    thinking_parts: list[str] | None = None,
    options: dict[str, Any] | None = None,
    emit_notice: bool = True,
    keep_alive: str = "5m",
    usage: dict[str, int] | None = None,
    error_sink: list[Exception] | None = None,
) -> str:
    """Stream one answer, forwarding reasoning as chat_thinking_chunk.

    A `think=True` pass can exhaust GPU memory and kill llama-server. When
    that happens with no text produced yet, retry once with `think=False`.
    If that fails too, the user gets a clean notice instead of a raw crash
    log; the caller still emits `chat_done` afterwards. DeepThink disables
    the notice so it can substitute its draft instead.
    """
    parts: list[str] = []
    if prefix:
        emit({"type": "chat_chunk", "id": req_id, "content": prefix})
        parts.append(prefix)

    attempts = [True, False] if think else [False]
    last_error: Exception | None = None
    for index, attempt_think in enumerate(attempts):
        try:
            _stream_call(
                model,
                messages,
                attempt_think,
                options or ANSWER_OPTIONS,
                emit,
                req_id,
                parts,
                thinking_parts,
                keep_alive=keep_alive,
                usage=usage,
            )
            return "".join(parts)
        except Exception as e:
            last_error = e
            _log(f"stream failed (think={attempt_think}): {e}")
            # Retry without reasoning only if nothing was streamed yet.
            if index + 1 < len(attempts) and "".join(parts) == prefix:
                continue
            break

    if last_error is not None:
        if error_sink is not None:
            error_sink.append(last_error)
        if not emit_notice:
            return "".join(parts)
        error_payload = ollama_generation_error_payload(last_error)
        error_message = str(error_payload["message"])
        emit({"type": "chat_chunk", "id": req_id, "content": error_message})
        emit({
            "type": "error",
            "id": req_id,
            "error": error_message,
            "payload": error_payload,
        })
        return "".join(parts) + error_message
    if not emit_notice:
        return "".join(parts)
    emit({"type": "chat_chunk", "id": req_id, "content": CRASH_NOTICE})
    return "".join(parts) + CRASH_NOTICE
