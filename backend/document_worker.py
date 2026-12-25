"""Architect and Supervisor dispatch for text-document questions."""

import time
from typing import Any

import ollama

from chat_engine import Emit, resolve_architect_model
from document_processor import chunk_text
from worker_events import emit_worker_step

DOCUMENT_SYSTEM_PROMPT = (
    "Answer the user's question using only the attached content. "
    "If it does not contain the answer, say so plainly and do not invent facts."
)
SUMMARY_PROMPT = (
    "Summarize the document findings below for a later answer. Preserve every "
    "fact relevant to the user's question, remove repetition, and be concise. "
    "Do not add facts that are not in the findings."
)


def _response_text(response: Any) -> str:
    message = response.get("message") if hasattr(response, "get") else getattr(response, "message", None)
    if hasattr(message, "get"):
        value = message.get("content")
    else:
        value = getattr(message, "content", None)
    return value if isinstance(value, str) else ""


def _document_call(
    model: str,
    question: str,
    chunk: str,
    *,
    options: dict[str, object] | None = None,
) -> str:
    response = ollama.chat(
        model=model,
        messages=[
            {"role": "system", "content": DOCUMENT_SYSTEM_PROMPT},
            {"role": "user", "content": f"Question:\n{question}\n\nDocument part:\n{chunk}"},
        ],
        options=options or {"num_predict": 1024, "temperature": 0.1},
        stream=False,
    )
    return _response_text(response).strip()


def _summarize_batch(model: str, question: str, batch: str) -> str:
    response = ollama.chat(
        model=model,
        messages=[
            {"role": "system", "content": SUMMARY_PROMPT},
            {"role": "user", "content": f"Question:\n{question}\n\nFindings:\n{batch}"},
        ],
        options={"num_predict": 1024, "temperature": 0.1},
        stream=False,
    )
    return _response_text(response).strip()


def _recursive_reduce(model: str, question: str, mapped_results: str) -> str:
    while len(mapped_results) > 6000:
        batches = chunk_text(mapped_results, max_chars=6000)
        summaries = [
            _summarize_batch(model, question, batch)
            for batch in batches
        ]
        reduced = "\n\n".join(summary for summary in summaries if summary)
        if not reduced or len(reduced) >= len(mapped_results):
            raise RuntimeError("Document summaries did not reduce the mapped results.")
        mapped_results = reduced
    return mapped_results


def run_document_text_qa(
    model: str,
    question: str,
    document_chunks: list[str],
    emit: Emit,
    req_id: Any,
    *,
    use_architect: bool,
    synthesize: bool = True,
    resolved_model: str | None = None,
) -> str:
    """Read document parts and optionally synthesize with the Supervisor."""
    if not document_chunks:
        return "I couldn't extract readable text from the attachment."

    document_model = resolved_model or (
        resolve_architect_model(model) if use_architect else model
    )
    worker = "Architect" if document_model != model else "Supervisor"
    extracted: list[str] = []
    total = len(document_chunks)
    for index, chunk in enumerate(document_chunks, start=1):
        action = (
            f"Reading document part {index} of {total}..."
            if worker == "Architect"
            else "Drafting answer..."
        )
        emit_worker_step(emit, req_id, worker, action)
        extracted.append(_document_call(document_model, question, chunk))
        if index < total:
            time.sleep(1)
    if total == 1:
        return extracted[0]

    mapped_results = "\n\n".join(
        f"Document part {index}:\n{result}"
        for index, result in enumerate(extracted, start=1)
        if result
    )
    if not mapped_results:
        return "The model could not extract relevant information from the document."
    mapped_results = _recursive_reduce(document_model, question, mapped_results)
    if not synthesize:
        return mapped_results
    emit_worker_step(emit, req_id, "Supervisor", "Drafting...")
    return _document_call(
        model,
        question,
        "The following are findings extracted from every part of the document. "
        "Synthesize them into one cohesive answer and resolve repetition:\n\n"
        + mapped_results,
        options={"num_predict": 2048, "temperature": 0.1},
    )
