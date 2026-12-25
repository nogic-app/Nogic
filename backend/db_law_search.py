"""Full-text law retrieval and citation formatting."""

import re
import sys
import unicodedata

from db import get_connection
from source_dedup import deduplicate_sources, preferred_law_name

STEM_SUFFIXES = ("ements", "ement", "ations", "ation", "es", "s", "e", "x")
MAX_TERM_DF_RATIO = 0.10
MIN_QUERY_TERMS = 3
MIN_ARTICLE_LENGTH = 80
MAX_ARTICLE_CHARS = 2000
_LAW_NUMBER_QUERY = re.compile(
    r"\b(\d{1,3})\s*[.\-]\s*(\d{1,3})(?:\s*[.\-]\s*(\d{1,3}))?\b"
)


def _requested_law_number(query):
    """Return the law number named in the query, e.g. ``12-90``."""
    match = _LAW_NUMBER_QUERY.search(query)
    if not match:
        return None
    return "-".join(group for group in match.groups() if group)


def _stem(word):
    """Strip a common French suffix so FTS5 prefix matching handles plurals
    and inflections ("jointes" -> "joint", "documents" -> "document")."""
    for suffix in STEM_SUFFIXES:
        if word.endswith(suffix):
            candidate = word[: len(word) - len(suffix)]
            if len(candidate) >= 5:
                return candidate
    return word


def _match_term(word):
    stem = _stem(word)
    return f'"{stem}"*' if stem != word else f'"{word}"'


def _document_frequency(conn, word):
    return conn.execute(
        "SELECT count(*) FROM law_articles WHERE law_articles MATCH ?",
        (_match_term(word),),
    ).fetchone()[0]


def search_law(query, limit=8):
    print(f"SEARCH QUERY: {query}", file=sys.stderr, flush=True)
    stop_words = {
        "a",
        "about",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "with",
        "au",
        "aux",
        "avec",
        "ce",
        "ces",
        "dans",
        "de",
        "des",
        "du",
        "elle",
        "en",
        "et",
        "eux",
        "il",
        "je",
        "la",
        "le",
        "les",
        "leur",
        "lui",
        "ma",
        "mais",
        "me",
        "meme",
        "mes",
        "moi",
        "mon",
        "ne",
        "nos",
        "notre",
        "nous",
        "ou",
        "par",
        "pas",
        "pour",
        "qu",
        "que",
        "qui",
        "sa",
        "se",
        "ses",
        "son",
        "sur",
        "ta",
        "te",
        "tes",
        "toi",
        "ton",
        "tu",
        "un",
        "une",
        "vos",
        "votre",
        "vous",
    }
    normalized_query = "".join(
        character
        for character in unicodedata.normalize("NFD", query)
        if unicodedata.category(character) != "Mn"
    )
    words = re.sub(r"[^\w\s]", " ", normalized_query).split()
    words = [
        word for word in words if word.casefold() not in stop_words and len(word) > 1
    ]
    if not words:
        return []
    unique_words = list(dict.fromkeys(word.casefold() for word in words))
    with get_connection() as conn:
        total = conn.execute("SELECT count(*) FROM law_articles").fetchone()[0]
        frequencies = sorted(
            ((_document_frequency(conn, word), word) for word in unique_words),
            key=lambda item: item[0],
        )
        if total:
            selected = [
                word
                for frequency, word in frequencies
                if frequency / total <= MAX_TERM_DF_RATIO
            ]
        else:
            selected = []
        if len(selected) < MIN_QUERY_TERMS:
            selected = [word for _, word in frequencies[:MIN_QUERY_TERMS]]
        dropped = [word for _, word in frequencies if word not in selected]
        if dropped:
            print(f"DROPPED TERMS: {' '.join(dropped)}", file=sys.stderr, flush=True)
        match_query = " OR ".join(_match_term(word) for word in selected)
        select_sql = (
            "SELECT law_name, article_num, content, page_num, sub_law, country, "
            "rank AS bm25_score "
            "FROM law_articles WHERE law_articles MATCH ? "
            "AND length(content) >= ?"
        )
        requested_law = _requested_law_number(query)
        rows = []
        if requested_law:
            # A question that names a law should cite that law. Numbers are
            # stored inconsistently ("12-90", "12.90"), and consolidated laws
            # often live under another law_name with the cited law in sub_law.
            variants = sorted({
                requested_law,
                requested_law.replace("-", "."),
                requested_law.replace("-", " "),
            })
            filters = " OR ".join(
                "law_name LIKE ? OR sub_law LIKE ?" for _ in variants
            )
            params = [match_query, MIN_ARTICLE_LENGTH]
            for variant in variants:
                params.extend([f"%{variant}%", f"%{variant}%"])
            rows = conn.execute(
                f"{select_sql} AND ({filters}) ORDER BY rank LIMIT ?",
                (*params, limit),
            ).fetchall()
        if not rows:
            rows = conn.execute(
                f"{select_sql} ORDER BY rank LIMIT ?",
                (match_query, MIN_ARTICLE_LENGTH, limit),
            ).fetchall()
    results = [dict(row) for row in rows]
    print(f"FOUND ARTICLES: {len(results)}", file=sys.stderr, flush=True)
    return results


def law_display_name(source):
    """Prefer the most informative Latin law name when an Arabic alias exists."""
    return preferred_law_name(source)


def format_law_results(results):
    formatted = []
    for article in deduplicate_sources(results):
        law_name = re.sub(r"\s*\([^)]*\)", "", law_display_name(article)).strip()
        content = article["content"].strip()
        if len(content) > MAX_ARTICLE_CHARS:
            content = content[:MAX_ARTICLE_CHARS].rstrip() + " […]"
        formatted.append(
            f"{law_name}, article {article['article_num']} "
            f"(page {article['page_num']}):\n{content}"
        )
    return "\n\n".join(formatted)
