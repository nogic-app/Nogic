"""Opt-in GBIF plant biodiversity lookups for range questions (ADR-126).

Local by default: nothing leaves the machine unless the user turns on
External APIs in Settings → Advanced *and* asks about a plant's range,
either with `/gbif "plant name"` or a direct distribution question. Every
answer carries the CC BY 4.0 attribution required by GBIF's data licence.
"""

from __future__ import annotations

import sys
from typing import Any

import httpx

from weather_api import external_apis_enabled  # one gate for every external API

SPECIES_MATCH_URL = "https://api.gbif.org/v1/species/match"
SPECIES_URL = "https://api.gbif.org/v1/species"
OCCURRENCE_URL = "https://api.gbif.org/v1/occurrence/search"
SPECIES_PAGE_URL = "https://www.gbif.org/species/"
USER_AGENT = "Nogic/1.3 (contact@nogic.app)"
TIMEOUT_SECONDS = 12
TOP_COUNTRIES = 8

ATTRIBUTION = (
    "Plant data by GBIF.org (CC BY 4.0), fetched live from an external "
    "service — not local data."
)
DISABLED_NOTICE = (
    "Plant biodiversity lookups are off. Nogic keeps everything on your "
    "machine unless you allow it otherwise: turn on External APIs in "
    "Settings → Advanced, then ask again."
)
USAGE_HINT = "Use /gbif <Latin name> — for example, /gbif Rosmarinus officinalis."
NO_MATCH = (
    "No match on GBIF for that name. GBIF matches scientific names, so try "
    "the Latin binomial."
)
NO_INTERNET = "No internet connection. The plant data could not be fetched."
NO_DATA = "GBIF returned no usable data for that plant."

# GBIF occurrence facets return ISO country codes only.
_COUNTRIES = {
    "ES": "Spain", "FR": "France", "PT": "Portugal", "GB": "United Kingdom",
    "IT": "Italy", "DE": "Germany", "US": "United States", "BR": "Brazil",
    "MA": "Morocco", "DZ": "Algeria", "TN": "Tunisia", "TR": "Turkey",
    "GR": "Greece", "HR": "Croatia", "BE": "Belgium", "NL": "Netherlands",
    "CH": "Switzerland", "AT": "Austria", "PL": "Poland", "SE": "Sweden",
    "DK": "Denmark", "FI": "Finland", "IE": "Ireland", "CZ": "Czechia",
    "HU": "Hungary", "RO": "Romania", "BG": "Bulgaria", "UA": "Ukraine",
    "IL": "Israel", "EG": "Egypt", "IN": "India", "JP": "Japan",
}
_CONTINENTS = {
    "EUROPE": "Europe", "AFRICA": "Africa", "ASIA": "Asia",
    "NORTH_AMERICA": "North America", "SOUTH_AMERICA": "South America",
    "OCEANIA": "Oceania",
}


def _log(message: str) -> None:
    print(f"[GBIF] {message}", file=sys.stderr, flush=True)


def _get(url: str, params: dict[str, Any]) -> tuple[Any, str | None]:
    """Return `(payload, error)`; error is `no_internet` or `no_data`."""
    try:
        response = httpx.get(
            url, params=params, headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, OSError):
        return None, "no_internet"
    except ValueError:
        return None, "no_data"
    return (payload, None) if isinstance(payload, (dict, list)) else (None, "no_data")


def _native_range(facets: Any) -> str:
    """Turn GBIF's country/continent facets into one readable range line."""
    if not isinstance(facets, list):
        return ""
    countries: list[str] = []
    continent = ""
    for facet in facets:
        if not isinstance(facet, dict):
            continue
        counts = facet.get("counts") if isinstance(facet.get("counts"), list) else []
        codes = [
            str(count.get("name")) for count in counts
            if isinstance(count, dict) and count.get("name")
        ]
        if facet.get("field") == "COUNTRY":
            countries = [_COUNTRIES.get(code, code) for code in codes][:TOP_COUNTRIES]
        elif facet.get("field") == "CONTINENT" and codes:
            continent = _CONTINENTS.get(codes[0], "")
    if not countries:
        return ""
    text = ", ".join(countries)
    return f"{text} (mostly {continent})" if continent else text


def fetch_plant_species_detailed(
    name: str, limit: int = 5
) -> tuple[list[dict[str, Any]], str | None]:
    """Resolve `name` on GBIF and return `(species records, error code)`.

    The error code is `disabled`, `no_internet`, `no_match`, `no_data`, or
    None on success. Common names are optional, so a failed vernacular
    lookup never fails the answer.
    """
    query = (name or "").strip()
    if not query:
        return [], "no_match"
    if not external_apis_enabled():
        _log("blocked: External APIs setting is off")
        return [], "disabled"
    match, error = _get(SPECIES_MATCH_URL, {"name": query})
    if error:
        return [], error
    if not isinstance(match, dict) or match.get("matchType") == "NONE":
        return [], "no_match"
    if not match.get("usageKey") or match.get("kingdom") not in (None, "Plantae"):
        return [], "no_match"
    key = int(match.get("acceptedUsageKey") or match.get("usageKey"))
    scientific = str(match.get("scientificName") or match.get("canonicalName") or query)

    common_names: list[str] = []
    vernacular, _ = _get(f"{SPECIES_URL}/{key}/vernacularNames", {"limit": 5})
    if isinstance(vernacular, dict):
        for item in vernacular.get("results") or []:
            label = str(item.get("vernacularName") or "").strip() if isinstance(item, dict) else ""
            if label and label not in common_names:
                common_names.append(label)
        common_names = common_names[:3]

    occurrences, error = _get(
        OCCURRENCE_URL,
        {"taxonKey": key, "limit": max(1, min(int(limit), 50)),
         "facet": ["country", "continent"], "facetLimit": TOP_COUNTRIES,
         "facetMincount": 1},
    )
    if error:
        return [], error
    if not isinstance(occurrences, dict):
        return [], "no_data"
    try:
        total = int(occurrences.get("count") or 0)
    except (TypeError, ValueError):
        total = 0
    _log(f"matched {scientific} key={key} occurrences={total}")
    return [{
        "scientific_name": scientific,
        "common_names": common_names,
        "native_range": _native_range(occurrences.get("facets")),
        "occurrences_count": total,
        "source_url": f"{SPECIES_PAGE_URL}{key}",
    }], None


def fetch_plant_species(name: str, limit: int = 5) -> list[dict[str, Any]]:
    """Public lookup: GBIF species records for `name`, or an empty list."""
    return fetch_plant_species_detailed(name, limit)[0]


def format_gbif_answer(species_data: list[dict[str, Any]]) -> str:
    """Render one citable, attributed GBIF block as Markdown."""
    if not species_data:
        return NO_MATCH
    blocks: list[str] = []
    for record in species_data:
        lines = [f"**{record.get('scientific_name') or 'Unknown species'}**", ""]
        common = record.get("common_names")
        if isinstance(common, list) and common:
            lines.append(f"- Common names: {', '.join(str(item) for item in common)}")
        native_range = str(record.get("native_range") or "").strip()
        lines.append(
            f"- Distribution: {native_range}" if native_range else
            "- Distribution: not enough GBIF occurrence data to describe one."
        )
        try:
            count = int(record.get("occurrences_count") or 0)
        except (TypeError, ValueError):
            count = 0
        lines.append(f"- Occurrence records on GBIF: {count:,}")
        if record.get("source_url"):
            lines.append(f"- Source: {record['source_url']}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n\n" + ATTRIBUTION
