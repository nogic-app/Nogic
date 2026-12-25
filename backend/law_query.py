"""Translate a landscape question into French keywords and retrieve articles."""

import re
import sys
from typing import Any

import ollama

from db import search_law

TRANSLATION_PROMPT = (
    "You convert a landscape question into French full-text search "
    "keywords for a Moroccan law database. Output ONLY 4 to 6 "
    "space-separated French words, lowercase, no punctuation, no "
    "explanation.\n"
    "Include three things when possible:\n"
    "1. the literal nouns from the question;\n"
    "2. the administrative act or request the question is about "
    "(apply or request -> 'demande'; permit -> 'permis'; "
    "authorization -> 'autorisation'; documents to submit -> "
    "'documents' or 'pieces');\n"
    "3. the legal concept (setback -> 'recul'; public road -> "
    "'voie publique'; heritage -> 'monuments historiques'; "
    "discharge into water -> 'rejet interdit').\n"
    "If the question concerns heritage, historic monuments, or "
    "Loi 22.80, always include 'monuments historiques'.\n"
    "Example: 'What must I submit to get a building permit?' -> "
    "documents demande pieces permis construire\n"
)


def _translate_query(question: str, model: str) -> str:
    """Ask the Supervisor model for French search keywords.

    Thinking models such as qwen3.5 spend the whole token budget on hidden
    reasoning and return an empty `content` string unless `think=False` is
    passed. Keep the budget small because the answer is only a few words.
    """
    try:
        response = ollama.chat(
            model=model,
            messages=[{
                "role": "user",
                "content": f"{TRANSLATION_PROMPT}Question: {question}",
            }],
            think=False,
            options={"temperature": 0.0, "num_predict": 60},
            stream=False,
        )
    except Exception as error:  # noqa: BLE001 - fall back to raw keywords
        print(
            f"[LAW-QUERY] translation failed: {type(error).__name__}: {error}",
            file=sys.stderr,
            flush=True,
        )
        return ""
    message = response.get("message", {}) if hasattr(response, "get") else {}
    content = message.get("content", "") if hasattr(message, "get") else ""
    if not isinstance(content, str):
        return ""
    content = re.sub(r"<thinking>.*?</thinking>", "", content, flags=re.DOTALL)
    return " ".join(content.split()).strip()


def get_law_sources(
    question: str,
    model: str,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Return the best matching law articles for a question.

    `limit` is lowered for DeepThink, whose plan/draft/critique passes need
    room inside the model's 4K context window.
    """
    translated_query = _translate_query(question, model)
    if not translated_query:
        # Never fail closed on a translation hiccup: the raw question still
        # carries useful legal terms for FTS5 (e.g. "loi 12-90", "recul").
        print(
            "[LAW-QUERY] empty translation; searching with the raw question",
            file=sys.stderr,
            flush=True,
        )
        translated_query = question
    sources = search_law(translated_query, limit=limit)
    if sources or translated_query.casefold() == question.casefold():
        return sources
    return search_law(question, limit=limit)
