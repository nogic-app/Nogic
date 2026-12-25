"""Deduplicate law citations before prompting or displaying them."""

from __future__ import annotations

import re
from typing import Any

_LAW_QUALIFIER = re.compile(r"\s*\([^)]*\)")
_ARABIC = re.compile(
    r"[\u0600-\u06ff\u0750-\u077f"
    r"\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]"
)


_LAW_NUMBER = re.compile(
    r"^(?P<prefix>Loi|Dahir)\s+(?:Loi\s*)?"
    r"(?P<number>\d+(?:[.\-]\d+)+)\s*(?:-?AR)?$",
    re.IGNORECASE,
)


def normalize_law_name(value: str) -> str:
    """Present Moroccan law numbers in the canonical hyphenated form.

    Stored names use dots ("Loi 22.80") and an Arabic-file suffix
    ("Loi Loi12.90-AR"), while citations and eval expectations use
    "Loi 22-80" / "Loi 12-90".
    """
    name = str(value or "").strip()
    name = re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()
    match = _LAW_NUMBER.match(name)
    if match:
        number = re.sub(r"[.\-]", "-", match.group("number"))
        return f"{match.group('prefix').title()} {number}"
    name = re.sub(r"\b(?:n\s*[°º]|no\.)\s*", "", name, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", name).strip()


_LAW_CITATION = re.compile(
    r"\b(Loi|Dahir)\s*(?:n\s*[°º]|no\.)?\s*"
    r"(\d{1,3})\s*[.\-]\s*(\d{1,3})(?:\s*[.\-]\s*(\d{1,3}))?",
    re.IGNORECASE,
)


_ORGANIC_LAW_CITATION = re.compile(
    r"\b(?:la\s+)?loi\s+organique\s*(?:n\s*[°º]|no\.)?\s*"
    r"(\d{1,3})\s*[.\-]\s*(\d{1,3})(?:\s*[.\-]\s*(\d{1,3}))?",
    re.IGNORECASE,
)


def normalize_law_citations(text: str) -> str:
    """Rewrite citations such as ``Loi n° 12.90`` as ``Loi 12-90``."""
    def _replace(match: re.Match[str]) -> str:
        number = "-".join(
            group for group in match.groups()[1:] if group
        )
        return f"{match.group(1).title()} {number}"

    # "loi organique n°113-14" is stored and cited as "Loi 113-14".
    def _replace_organic(match: re.Match[str]) -> str:
        number = "-".join(group for group in match.groups() if group)
        return f"Loi {number}"

    text = _ORGANIC_LAW_CITATION.sub(_replace_organic, text)
    return _LAW_CITATION.sub(_replace, text)


_ENGLISH_LAW_CITATION = re.compile(
    r"\bLaw\s+(\d{1,3})\s*[.\-]\s*(\d{1,3})(?:\s*[.\-]\s*(\d{1,3}))?",
    re.IGNORECASE,
)


def align_law_designation(answer: str, question: str) -> str:
    """Match the user's law wording when answering in another language.

    A French question ("loi 7-81") answered with "Law 7-81" still refers to the
    same statute, but the canonical local name is "Loi 7-81". Aligning the
    designation keeps citations consistent with the library's names.
    """
    if not re.search(r"\bloi\b", question, re.IGNORECASE):
        return answer

    def _replace(match: re.Match[str]) -> str:
        number = "-".join(group for group in match.groups() if group)
        return f"Loi {number}"

    return _ENGLISH_LAW_CITATION.sub(_replace, answer)


def preferred_law_name(source: dict[str, Any]) -> str:
    """Prefer the most informative Latin law name when Arabic aliases exist."""
    sub_law = str(source.get("sub_law") or "").strip()
    law_name = str(source.get("law_name") or "").strip()
    if sub_law and not _ARABIC.search(sub_law):
        return normalize_law_name(sub_law)
    if law_name and not _ARABIC.search(law_name):
        return normalize_law_name(law_name)
    return normalize_law_name(sub_law or law_name)


def _source_key(source: dict[str, Any]) -> tuple[str, str, str] | None:
    country = str(source.get("country") or "MA").strip().casefold()
    law_name = preferred_law_name(source)
    law_name = _ARABIC.sub("", law_name)
    normalized_law = re.sub(
        r"\s+", "", _LAW_QUALIFIER.sub("", law_name).casefold()
    )
    article = re.sub(r"\s+", "", str(source.get("article_num") or "")).casefold()
    return (
        (country, normalized_law, article)
        if country and normalized_law and article
        else None
    )


def deduplicate_sources(
    sources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Keep one citation per law/article, preferring its Latin name."""
    unique: list[dict[str, Any]] = []
    seen: dict[tuple[str, str, str], int] = {}
    for source in sources:
        key = _source_key(source)
        if key is not None and key in seen:
            index = seen[key]
            previous = unique[index]
            if _latin_preference(source) > _latin_preference(previous):
                unique[index] = source
            continue
        if key is not None:
            seen[key] = len(unique)
        unique.append(source)
    return unique


def _latin_preference(source: dict[str, Any]) -> tuple[bool, int, int]:
    name = _LAW_QUALIFIER.sub("", preferred_law_name(source)).strip()
    return (
        not bool(_ARABIC.search(name)),
        len(_ARABIC.sub("", name).strip()),
        len(name),
    )
