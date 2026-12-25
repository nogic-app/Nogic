"""Relevance checks for law retrieval before showing local citations."""

import re
import unicodedata
from typing import Any

# FTS5 BM25 scores are negative; values closer to zero are weaker matches.
MIN_BM25_SCORE = -4.0

JURISDICTION_CODES = {
    "morocco": "MA",
    "moroccan": "MA",
    "japan": "JP",
    "france": "FR",
    "united states": "US",
    "usa": "US",
    "america": "US",
    "united kingdom": "GB",
    "spain": "ES",
    "germany": "DE",
    "canada": "CA",
    "italy": "IT",
    "china": "CN",
    "india": "IN",
    "australia": "AU",
    "south korea": "KR",
    "korea": "KR",
    "netherlands": "NL",
    "belgium": "BE",
    "turkey": "TR",
    "egypt": "EG",
    "south africa": "ZA",
    "brazil": "BR",
    "mexico": "MX",
    "argentina": "AR",
    "nigeria": "NG",
    "new zealand": "NZ",
    "russia": "RU",
    "indonesia": "ID",
    "pakistan": "PK",
    "philippines": "PH",
    "sweden": "SE",
    "norway": "NO",
    "denmark": "DK",
    "switzerland": "CH",
    "greece": "GR",
    "ireland": "IE",
    "poland": "PL",
    "austria": "AT",
    "thailand": "TH",
    "vietnam": "VN",
    "singapore": "SG",
    "taiwan": "TW",
    "united arab emirates": "AE",
    "uae": "AE",
}

CITY_CODES = {
    "tokyo": "JP",
    "rabat": "MA",
    "casablanca": "MA",
    "marrakech": "MA",
    "marrakesh": "MA",
    "fes": "MA",
    "fez": "MA",
    "tangier": "MA",
    "tanger": "MA",
    "meknes": "MA",
    "agadir": "MA",
    "oujda": "MA",
    "chefchaouen": "MA",
    "tetouan": "MA",
    "kenitra": "MA",
    "el jadida": "MA",
    "essaouira": "MA",
    "nador": "MA",
    "safi": "MA",
    "taza": "MA",
    "paris": "FR",
    "london": "GB",
    "new york": "US",
    "washington": "US",
    "berlin": "DE",
    "madrid": "ES",
    "rome": "IT",
    "beijing": "CN",
    "delhi": "IN",
    "sydney": "AU",
    "toronto": "CA",
    "seoul": "KR",
    "amsterdam": "NL",
    "brussels": "BE",
    "istanbul": "TR",
    "cairo": "EG",
    "sao paulo": "BR",
    "mexico city": "MX",
    "buenos aires": "AR",
    "lagos": "NG",
    "auckland": "NZ",
    "moscow": "RU",
    "jakarta": "ID",
    "karachi": "PK",
    "manila": "PH",
    "stockholm": "SE",
    "oslo": "NO",
    "copenhagen": "DK",
    "zurich": "CH",
    "athens": "GR",
    "dublin": "IE",
    "warsaw": "PL",
    "vienna": "AT",
    "bangkok": "TH",
    "hanoi": "VN",
    "singapore": "SG",
    "taipei": "TW",
    "dubai": "AE",
}

_LOCATION_WORDS = frozenset({
    "agricultural", "area", "areas", "building", "city", "coastal",
    "commercial", "construction", "country", "district", "environment",
    "industrial", "law", "laws", "legislation", "local", "metropolitan",
    "municipal", "national", "permit", "permits", "planning", "protected",
    "region", "regional", "regulation", "regulations", "residential",
    "rural", "setback", "setbacks", "site", "urban", "zone", "zones",
    "zoning",
})


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.casefold())
    without_accents = "".join(
        character
        for character in decomposed
        if unicodedata.category(character) != "Mn"
    )
    return " ".join(re.sub(r"[^a-z0-9]+", " ", without_accents).split())


_CODE_PATTERN = re.compile(
    r"\bcode\s+(?:g[ée]n[ée]ral\s+)?"
    r"(?:des\s+|du\s+|de\s+la\s+|de\s+l['’]\s*)?"
    r"([a-zà-ÿ][a-zà-ÿ'’ -]{2,44})",
    re.IGNORECASE,
)
_CODE_NOISE = {
    "marocain", "marocaine", "maroc", "francais", "francaise", "tunisien",
    "tunisienne", "saoudien", "saoudienne", "algerien", "egyptien",
}


def _named_code_uncovered(question: str, results: list[dict[str, Any]]) -> bool:
    """Detect a named legal code that the retrieved articles never mention.

    FTS returns its best eight articles even when the question names a code
    outside the library (tax, labour, traffic, criminal, commercial). If no
    retrieved article references that code, the matches cannot answer it.
    """
    corpus = _normalize(
        " ".join(
            str(result.get(field) or "")
            for result in results
            for field in ("law_name", "sub_law", "content")
        )
    )
    for match in _CODE_PATTERN.finditer(question):
        phrase = _normalize(match.group(0))
        words = [word for word in phrase.split() if word not in _CODE_NOISE]
        phrase = " ".join(words)
        if len(phrase.split()) < 2:
            continue
        if phrase not in corpus:
            return True
    return False


def _explicit_jurisdiction(question: str) -> str | None:
    normalized = _normalize(question)
    aliases = {**JURISDICTION_CODES, **CITY_CODES}
    for alias in sorted(aliases, key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", normalized):
            return alias

    match = re.search(
        r"\b(?:in|within|near|around)\s+(?:the\s+city\s+of\s+)?"
        r"([a-z][a-z -]{1,40})",
        question,
        re.IGNORECASE,
    )
    if not match:
        return None

    candidate = _normalize(match.group(1))
    words = [word for word in candidate.split() if word not in _LOCATION_WORDS]
    if not words:
        return None
    candidate = " ".join(words[:3])
    return candidate or None


def _jurisdiction_mismatch(question: str, results: list[dict[str, Any]]) -> bool:
    """Return True when the question names a jurisdiction the results lack."""
    countries = {
        str(result.get("country") or "").strip().upper()
        for result in results
        if result.get("country")
    }
    jurisdiction = _explicit_jurisdiction(question)
    if not jurisdiction:
        return False
    normalized_jurisdiction = _normalize(jurisdiction)
    expected_country = (
        JURISDICTION_CODES.get(normalized_jurisdiction)
        or CITY_CODES.get(normalized_jurisdiction)
    )
    if expected_country and countries and expected_country not in countries:
        return True
    if (
        expected_country
        and expected_country in countries
        and expected_country != "MA"
        and normalized_jurisdiction in CITY_CODES
        and not re.search(
            rf"\b{re.escape(normalized_jurisdiction)}\b",
            _normalize(str(results[0].get("content") or "")),
        )
    ):
        return True
    if not expected_country:
        corpus_text = " ".join(
            _normalize(
                " ".join(
                    str(result.get(field) or "")
                    for field in ("law_name", "content")
                )
            )
            for result in results
        )
        if normalized_jurisdiction not in corpus_text:
            return True
    return False


def is_law_out_of_scope(
    question: str,
    results: list[dict[str, Any]],
) -> bool:
    """Detect a question about a jurisdiction or code outside the library."""
    if not results:
        return False
    return _jurisdiction_mismatch(question, results) or _named_code_uncovered(
        question, results
    )


def is_law_retrieval_relevant(
    question: str,
    results: list[dict[str, Any]],
) -> bool:
    """Reject law matches for a different jurisdiction or weak BM25 evidence."""
    if not results:
        return False
    if is_law_out_of_scope(question, results):
        return False
    score = results[0].get("bm25_score")
    if isinstance(score, (int, float)) and score > MIN_BM25_SCORE:
        question_terms = set(_normalize(question).split()) - {
            "a", "an", "and", "are", "as", "be", "by", "do", "does", "for",
            "from", "how", "in", "is", "it", "of", "on", "or", "the", "to",
            "what", "when", "where", "which", "who", "why", "with",
        }
        source_text = _normalize(
            " ".join(
                str(results[0].get(field) or "")
                for field in ("law_name", "content")
            )
        )
        source_terms = set(source_text.split())
        if question_terms and len(question_terms & source_terms) >= min(
            2, len(question_terms)
        ):
            return True
    return not (
        isinstance(score, (int, float)) and score > MIN_BM25_SCORE
    )
