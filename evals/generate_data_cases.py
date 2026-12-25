"""Plant and landscape-architecture eval cases grounded in bundled JSON data."""

import re
from typing import Any
from urllib.parse import urlparse

from qa_generation import DATA_DIR, RNG, load_data, make_case

STOP_WORDS = {
    "about",
    "according",
    "and",
    "are",
    "for",
    "from",
    "generally",
    "in",
    "may",
    "of",
    "on",
    "provide",
    "should",
    "that",
    "the",
    "this",
    "where",
    "with",
    "would",
}


def plant_cases() -> list[dict[str, Any]]:
    plants = load_data(DATA_DIR / "plants.json")
    if len(plants) < 60:
        raise ValueError("Plant generation needs at least 60 loaded plant rows.")
    if len(plants) <= 120:
        single_count = 120 - len(plants)
        groups = [[plant] for plant in plants[:single_count]]
        remaining = plants[single_count:]
        groups.extend(
            remaining[index : index + 2] for index in range(0, len(remaining), 2)
        )
    else:
        groups = [plants[index::60] for index in range(60)]
    cases = []
    for index, group in enumerate(groups):
        names = [str(plant["latin_name"]) for plant in group]
        terms = []
        for plant in group:
            domain = urlparse(str(plant["source_url"])).hostname or ""
            terms.extend(
                (
                    str(plant["latin_name"]),
                    domain,
                    str(plant["water_need"]),
                    str(plant["sun_exposure"]),
                )
            )
        cases.append(
            make_case(
                f"plant_{index + 1:03}",
                "plant_rag",
                f"Tell me about {', and '.join(names)}, including each plant's "
                "water needs and sun exposure.",
                ["plant_table"],
                {"type": "content_match", "must_contain": list(dict.fromkeys(terms))},
                ["plant", "lookup", "properties"],
            )
        )

    latin_names = {str(plant["latin_name"]).casefold() for plant in plants}
    genera = sorted({str(plant["latin_name"]).split()[0] for plant in plants})
    for index in range(20):
        genus = RNG.choice(genera)
        fake_name = f"{genus} nogicae{index + 1:02}"
        while fake_name.casefold() in latin_names:
            fake_name += "x"
        cases.append(
            make_case(
                f"plant_{index + 61:03}",
                "plant_rag",
                f"Tell me about the plant {fake_name}",
                ["plant_table"],
                {"type": "refusal", "must_contain": ["Not in the table"]},
                ["plant", "refusal", "not_in_table"],
            )
        )
    return cases


def _rule_terms(rule: str) -> list[str]:
    terms = re.findall(
        r"\b\d+(?:[.,]\d+)?\s*(?:km/h|mm|cm|m|%|degrees?)\b", rule, re.IGNORECASE
    )
    words = re.findall(r"[^\W\d_]+", rule, re.UNICODE)
    keywords = sorted(
        {
            word
            for word in words
            if len(word) >= 4 and word.casefold() not in STOP_WORDS
        },
        key=lambda word: (-len(word), word.casefold()),
    )
    for word in keywords:
        if len(terms) >= 3:
            break
        if word.casefold() not in {term.casefold() for term in terms}:
            terms.append(word)
    return terms[:3]


def la_cases() -> list[dict[str, Any]]:
    corpus = load_data(DATA_DIR / "nogic_la_corpus.json")
    candidates = [
        row
        for row in corpus
        if isinstance(row, dict)
        and isinstance(row.get("topic"), str)
        and isinstance(row.get("rule"), str)
        and len(_rule_terms(row["rule"])) >= 2
    ]
    if len(candidates) < 60:
        raise ValueError("LA corpus needs at least 60 rules with usable terms.")
    selected = RNG.sample(candidates, 60)
    return [
        make_case(
            f"la_prog_{index:03}",
            "la_knowledge",
            f"For {row['topic']}, what design guidance is given by the corpus? "
            f"Consider this rule: {row['rule']}",
            ["la_corpus"],
            {"type": "content_match", "must_contain": _rule_terms(row["rule"])},
            ["la_knowledge", "corpus"],
        )
        for index, row in enumerate(selected, 1)
    ]
