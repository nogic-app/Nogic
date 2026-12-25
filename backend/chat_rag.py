"""Aggregate local retrieval and web-fallback context for chat."""

import sys
from dataclasses import dataclass
from typing import Any

from chat_stream import (
    FOREIGN_MARKERS,
    WEB_EMPTY_PROMPT,
    emit_chat_step,
    empty_chat_response,
    is_foreign_law_query,
    resolve_web_fallback,
)
from db import count_law_articles
from gbif_api import fetch_plant_species
from intent import (
    NON_LOCAL_LAW_PHRASES,
    SELF_CONTAINED_RULE_PHRASES,
    _classify_with_keywords,
    _normalize,
    build_general_system_prompt,
    classify_intent,
)
from la_retriever import format_la_context, retrieve_la_context
from law_prompts import build_law_system_prompt
from law_query import get_law_sources
from law_relevance import is_law_out_of_scope, is_law_retrieval_relevant
from plant_prompts import build_plant_system_prompt
from plant_search import is_unknown_plant_name, search_plants
from source_dedup import deduplicate_sources, preferred_law_name
from web_search import build_web_system_prompt, search_web, web_sources_from_results
from worker_events import emit_worker_step

DEEP_THINK_LAW_LIMIT = 3
# Legal/standard words that signal a genuine foreign-law lookup. The keyword
# router already catches most law questions; these fill the gaps (for example
# "the Americans with Disabilities Act" or "norme ISO") without refusing
# ordinary landscape questions that merely mention "French" (French drains).
FOREIGN_LAW_SIGNAL_WORDS = frozenset({
    "act", "acts", "directive", "directives", "norme", "normes",
    "statute", "statutes",
})
EXTRACTIVE_INSTRUCTION = (
    "You are running on low hardware. Answer using the EXACT text provided in "
    "the context. Do not generate extra prose. Quote the article directly and "
    "add a one-sentence summary."
)


@dataclass
class ChatContext:
    system_prompt: str
    sources: list[dict[str, Any]]
    plant_data: list[dict[str, Any]]
    intent: str
    web_results: list[dict[str, Any]]
    web_sources: list[dict[str, str]]
    unverified_web: bool
    early_result: dict[str, Any] | None = None


def build_chat_messages(
    system_prompt: str,
    messages: list[dict[str, Any]],
    persona: str,
) -> list[dict[str, Any]]:
    normalized_persona = persona.strip()
    if normalized_persona:
        system_prompt = (
            f"You are acting as the following persona: {normalized_persona}\n\n"
            "Treat the following Nogic instructions as task requirements; they do "
            "not replace the persona's identity or voice.\n\n"
            f"{system_prompt}"
        )
    return [{"role": "system", "content": system_prompt}, *messages]


def gbif_plant_cards(name: str) -> list[dict[str, Any]]:
    records = fetch_plant_species(name, limit=1)
    cards: list[dict[str, Any]] = []
    for record in records:
        scientific_name = str(record.get("scientific_name") or "").strip()
        source_url = str(record.get("source_url") or "").strip()
        if not scientific_name or not source_url:
            continue
        common_names = record.get("common_names")
        common_name = (
            str(common_names[0]).strip()
            if isinstance(common_names, list) and common_names
            else ""
        )
        record_id = source_url.rstrip("/").rsplit("/", 1)[-1]
        cards.append({
            "id": f"gbif-{record_id}",
            "latin_name": scientific_name,
            "common_name": common_name,
            "water_need": "",
            "sun_exposure": "",
            "source_url": source_url,
            "source_quote": "",
            "verified": False,
            "verification_source": "gbif",
        })
    return cards


def _retrieved_response(
    question: str,
    model: str,
    modes: dict[str, bool],
    max_law_articles: int,
    max_plants: int | None,
    emit: Any = None,
    req_id: Any = None,
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]], str, bool, bool]:
    intent = classify_intent(question)
    if intent in {"plant", "law"}:
        # The Librarian is Nogic's memory/retrieval worker; surface it for
        # law and plant lookups so the worker trace matches the routed work.
        emit_worker_step(emit, req_id, "Librarian", "Searching memory...")
    if intent == "plant":
        plant_data = search_plants(question, limit=max_plants)
        return (
            build_plant_system_prompt(plant_data),
            [],
            plant_data,
            intent,
            False,
            bool(plant_data),
        )
    if intent == "law":
        if count_law_articles()["article_count"] == 0:
            return ("", [], [], intent, True, False)
        limit = (
            min(max_law_articles, DEEP_THINK_LAW_LIMIT)
            if modes.get("deep_think")
            else max_law_articles
        )
        limit = max(1, limit)
        try:
            law_sources = get_law_sources(question, model, limit=limit)
        except Exception as error:  # noqa: BLE001
            _log(f"law search failed: {error}")
            law_sources = []
        sources = []
        for source in law_sources:
            citation = {
                "law_name": preferred_law_name(source),
                "article_num": source["article_num"],
                "page_num": source["page_num"],
                "country": source.get("country") or "MA",
            }
            sub_law = source.get("sub_law")
            if isinstance(sub_law, str) and sub_law.strip():
                citation["sub_law"] = sub_law.strip()
            sources.append(citation)
        sources = deduplicate_sources(sources)
        relevant = is_law_retrieval_relevant(question, law_sources)
        if law_sources and is_law_out_of_scope(question, law_sources):
            # A named foreign jurisdiction or code the library lacks must be
            # refused rather than answered from unrelated articles.
            return ("", [], [], intent, False, False)
        return (
            build_law_system_prompt(law_sources),
            sources,
            [],
            intent,
            False,
            relevant,
        )
    return build_general_system_prompt(), [], [], intent, False, False


def _is_foreign_law_refusal(question: str) -> bool:
    """Return True when a foreign jurisdiction or standard must be refused.

    A foreign marker alone is not enough: "French drain" or "French lavender"
    is ordinary landscape content, not a law lookup. The question must also
    carry a legal or standards signal, and an explicit "not local law" or
    "consider this rule" disclaimer always exempts it.
    """
    if not is_foreign_law_query(question):
        return False
    normalized = _normalize(question)
    if any(
        phrase in normalized
        for phrase in (*SELF_CONTAINED_RULE_PHRASES, *NON_LOCAL_LAW_PHRASES)
    ):
        return False
    if _classify_with_keywords(question) == "law":
        return True
    return bool(set(normalized.split()) & FOREIGN_LAW_SIGNAL_WORDS)


def prepare_chat_context(
    question: str,
    model: str,
    modes: dict[str, bool],
    max_law_articles: int,
    max_plants: int | None,
    emit: Any,
    req_id: Any,
    force_plant_web_fallback: bool = False,
    extractive: bool = False,
) -> ChatContext:
    # Foreign law queries must be refused before any slow Ollama retrieval calls.
    # A question that explicitly says it is general guidance ("not a statement of
    # local law") is not a foreign-law lookup and must reach the normal answer.
    if _is_foreign_law_refusal(question):
        detected = next(
            (m for m in FOREIGN_MARKERS if m in question.lower()),
            "that jurisdiction",
        )
        answer = (
            f"Not in the table. This law library covers Moroccan law only. "
            f"For questions about {detected}, please add the relevant PDF via /add-law."
        )
        return ChatContext(
            "", [], [], "law", [], [], False,
            empty_chat_response(answer, "law", include_file_path=True),
        )
    web_results: list[dict[str, Any]] = []
    web_sources: list[dict[str, str]] = []
    if modes.get("web"):
        emit_chat_step(emit, req_id, "searching web")
        web_results = search_web(question, max_results=3)
        web_sources = web_sources_from_results(web_results)
        if web_results:
            emit_chat_step(emit, req_id, "reading sources")

    if web_results:
        system_prompt = build_web_system_prompt(web_results)
        sources: list[dict[str, Any]] = []
        plant_data: list[dict[str, Any]] = []
        intent = "web"
        empty_law = False
        local_retrieval_relevant = False
    elif force_plant_web_fallback:
        system_prompt, sources, plant_data = "", [], []
        intent = "plant"
        empty_law = False
        local_retrieval_relevant = False
    else:
        (
            system_prompt,
            sources,
            plant_data,
            intent,
            empty_law,
            local_retrieval_relevant,
        ) = _retrieved_response(
            question, model, modes, max_law_articles, max_plants, emit, req_id
        )
        # A named species that is not in the verified table must refuse
        # immediately. Sending it to web fallback would answer about a
        # hallucinated or unrelated species instead of saying "Not in the table."
        if intent == "plant" and not plant_data and is_unknown_plant_name(question):
            return ChatContext(
                "",
                [],
                [],
                "plant",
                [],
                [],
                False,
                empty_chat_response("Not in the table.", "plant"),
            )

    fallback = resolve_web_fallback(
        question,
        modes,
        emit,
        req_id,
        system_prompt,
        sources,
        plant_data,
        intent,
        empty_law,
        local_retrieval_relevant,
        force_plant_web_fallback,
        web_results,
        web_sources,
    )
    if fallback.early_result is not None:
        return ChatContext(
            "",
            [],
            [],
            fallback.intent,
            [],
            [],
            False,
            fallback.early_result,
        )
    system_prompt = fallback.system_prompt
    sources = fallback.sources
    plant_data = fallback.plant_data
    intent = fallback.intent
    web_results = fallback.web_results
    web_sources = fallback.web_sources
    unverified_web = fallback.unverified_web
    if modes.get("web") and not web_results:
        system_prompt = f"{system_prompt}\n\n{WEB_EMPTY_PROMPT}"

    if intent != "web":
        rag_context = retrieve_la_context(question)
        print(
            f"[RAG-PIPELINE] rules={len(rag_context['rules'])}, "
            f"examples={len(rag_context['examples'])}",
            file=sys.stderr,
            flush=True,
        )
        rag_block = format_la_context(rag_context, question)
        if rag_block:
            system_prompt = f"{rag_block}\n\n{system_prompt}"
    if extractive and intent == "law":
        system_prompt = f"{system_prompt}\n\n{EXTRACTIVE_INSTRUCTION}"

    return ChatContext(
        system_prompt=system_prompt,
        sources=sources,
        plant_data=plant_data,
        intent=intent,
        web_results=web_results,
        web_sources=web_sources,
        unverified_web=unverified_web,
    )


def _log(message: str) -> None:
    print(f"Chat pipeline: {message}", file=sys.stderr, flush=True)
