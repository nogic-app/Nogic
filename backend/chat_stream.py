"""Emit chat events and resolve event-driven response fallbacks."""

import sys
import threading
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from db import get_settings
from web_search import format_web_results, search_web, web_sources_from_results
from worker_events import Emit

INTERNET_CACHE_SECONDS = 300.0
WEB_EMPTY_PREFIX = "Web search found no usable results. Answering from local knowledge.\n\n"
WEB_EMPTY_PROMPT = (
    "Web search was requested but returned no usable results. Answer from general knowledge. "
    "The app already tells the user that the search found nothing, so do not "
    "repeat that notice, and do not claim that you searched the web.")
_internet_check_lock = threading.Lock()
_internet_check_cached_at: float | None = None
_internet_check_cached_result = False


@dataclass
class WebFallback:
    system_prompt: str
    sources: list[dict[str, Any]]
    plant_data: list[dict[str, Any]]
    intent: str
    web_results: list[dict[str, Any]]
    web_sources: list[dict[str, str]]
    unverified_web: bool
    early_result: dict[str, Any] | None = None


def emit_chat_chunk(emit: Emit, req_id: Any, content: str) -> None:
    emit({"type": "chat_chunk", "id": req_id, "content": content})


def emit_chat_step(emit: Emit, req_id: Any, step: str) -> None:
    emit({"type": "chat_step", "id": req_id, "step": step})


def empty_chat_response(
    answer: str,
    intent: str,
    include_file_path: bool = False,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "answer": answer, "sources": [], "plant_data": [], "site_data": None,
        "intent": intent, "web_used": False, "thinking": "",
    }
    if include_file_path:
        result["generated_file_path"] = None
    return result


def has_internet() -> bool:
    global _internet_check_cached_at, _internet_check_cached_result

    now = time.monotonic()
    with _internet_check_lock:
        if (
            _internet_check_cached_at is not None
            and now - _internet_check_cached_at < INTERNET_CACHE_SECONDS
        ):
            return _internet_check_cached_result
        try:
            request = Request("https://duckduckgo.com", method="HEAD")
            with urlopen(request, timeout=0.5):
                pass
            _internet_check_cached_result = True
        except HTTPError:
            _internet_check_cached_result = True
        except Exception:  # noqa: BLE001
            _internet_check_cached_result = False
        _internet_check_cached_at = time.monotonic()
        return _internet_check_cached_result


LOCAL_LAW_MARKERS = [
    "loi", "dahir",
    "22-80", "12-90", "25-90", "66-12", "36-15", "81-12", "22-07", "11-03",
    "7-81", "28-00", "13-03", "113-14", "10-95", "1-60-063",
]

FOREIGN_MARKERS = [
    "french", "france", "français", "française",
    "americans with disabilities", "ada",
    "uk town", "uk planning",
    "tunisian", "tunisien", "tunisienne",
    "algeria", "algerian", "algérien", "algérienne",
    "saudi", "dubai",
    "eu water", "iso", "british", "german", "spanish", "italian",
]


def _marker_in(text: str, marker: str) -> bool:
    """Match a marker as a whole word so "ada" cannot hit "ladanifer"."""
    import re

    return re.search(
        rf"(?<![\w]){re.escape(marker)}(?![\w])", text
    ) is not None


def is_foreign_law_query(query: str) -> bool:
    q = query.lower()
    has_foreign = any(_marker_in(q, marker) for marker in FOREIGN_MARKERS)
    has_local_law = any(_marker_in(q, marker) for marker in LOCAL_LAW_MARKERS)
    return has_foreign and not has_local_law


def _foreign_law_refusal(question: str) -> WebFallback:
    detected = next(
        (m for m in FOREIGN_MARKERS if _marker_in(question.lower(), m)),
        "that jurisdiction",
    )
    answer = (
        f"Not in the table. This law library does not cover {detected}. "
        "Please add the relevant PDF via /add-law."
    )
    return WebFallback(
        "", [], [], "law", [], [], False,
        empty_chat_response(answer, "law", include_file_path=True),
    )


def resolve_web_fallback(
    question: str,
    modes: dict[str, bool],
    emit: Emit,
    req_id: Any,
    system_prompt: str,
    sources: list[dict[str, Any]],
    plant_data: list[dict[str, Any]],
    intent: str,
    empty_law: bool,
    local_retrieval_relevant: bool,
    force_plant_web_fallback: bool,
    web_results: list[dict[str, Any]],
    web_sources: list[dict[str, str]],
) -> WebFallback:
    local_results = [*sources, *plant_data]
    local_sources = sources
    local_plant_data = plant_data
    # Foreign law queries must be refused, never sent to web search.
    if intent == "law" and is_foreign_law_query(question):
        return _foreign_law_refusal(question)
    # Law queries with no local matches should refuse rather than taint the
    # answer with unverified web content.
    if intent == "law" and len(local_results) == 0:
        return _foreign_law_refusal(question)
    fallback_needed = (
        force_plant_web_fallback
        or len(local_results) == 0
    )
    unverified_web = False
    try:
        web_fallback_enabled = (
            get_settings().get("web_fallback_enabled", "true") == "true"
        )
        if web_fallback_enabled:
            print(
                f"DEBUG FALLBACK: Query='{question}', "
                f"Local Results={len(local_results)}",
                file=sys.stderr,
                flush=True,
            )
        if (
            web_fallback_enabled
            and not modes.get("web")
            and intent in {"law", "plant"}
            and not empty_law
            and fallback_needed
            and has_internet()
        ):
            emit_chat_step(emit, req_id, "searching web")
            fallback_results = search_web(question, max_results=3)
            if fallback_needed and fallback_results:
                unverified_web = True
                sources = []
                plant_data = []
                web_results = fallback_results
                web_sources = web_sources_from_results(web_results)
                system_prompt = (
                    "The user's local database does not contain the answer. "
                    "Answer using ONLY the provided web search results. You "
                    "MUST state that this is an unverified web search.\n\n"
                    "Web search results:\n"
                    f"{format_web_results(web_results)}"
                )
                intent = "web"
                empty_law = False
            elif (
                fallback_needed
                and not local_retrieval_relevant
                and not empty_law
                and intent == "law"
            ):
                # Only law answers must refuse when nothing verifies them.
                # General and plant questions still get a useful model answer
                # (with the web caveat) instead of a bare refusal.
                answer = (
                    "Not in the table. I couldn't verify this against the local law library, "
                    "and Web search returned no usable results."
                )
                emit_chat_chunk(emit, req_id, answer)
                return WebFallback(
                    "", [], [], intent, [], [], False,
                    empty_chat_response(answer, intent, include_file_path=True),
                )
            else:
                unverified_web = False
                sources = local_sources
                plant_data = local_plant_data
    except Exception as error:  # noqa: BLE001
        _log(f"web fallback failed: {type(error).__name__}: {error}")
        unverified_web = False
        web_results = []
        web_sources = []
        sources = local_sources
        plant_data = local_plant_data

    if force_plant_web_fallback and not unverified_web:
        answer = "Not in the table, and no GBIF records found."
        emit_chat_chunk(emit, req_id, answer)
        return WebFallback(
            "", [], [], "plant", [], [], False, empty_chat_response(answer, "plant")
        )
    if empty_law:
        answer = (
            "Your law library is empty. Type /add-law to upload a PDF of your "
            "country's environmental and landscape laws."
        )
        emit_chat_chunk(emit, req_id, answer)
        return WebFallback(
            "", [], [], intent, [], [], False,
            empty_chat_response(answer, intent, include_file_path=True),
        )
    return WebFallback(
        system_prompt,
        sources,
        plant_data,
        intent,
        web_results,
        web_sources,
        unverified_web,
    )


def _log(message: str) -> None:
    print(f"Chat pipeline: {message}", file=sys.stderr, flush=True)
