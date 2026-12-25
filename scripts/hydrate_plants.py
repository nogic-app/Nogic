"""Fetch source pages and hydrate new plant records with source quotes."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup, Tag

ROOT = Path(__file__).resolve().parents[1]
PLANTS_PATH = ROOT / "backend" / "data" / "new_plants.json"
REQUEST_DELAY_SECONDS = 1
REQUEST_TIMEOUT_SECONDS = 20
USER_AGENT = "NogicPlantQuoteHydrator/1.0 (local research tool)"
SPACE_PATTERN = re.compile(r"\s+")
WATER_OR_SUN_PATTERN = re.compile(
    r"\b(?:water|sun|sunny|sunlight|light)\b", re.IGNORECASE
)


def _text(element: Tag) -> str:
    return SPACE_PATTERN.sub(" ", element.get_text(" ", strip=True)).strip()


def _valid_quote(value: str) -> str | None:
    quote = SPACE_PATTERN.sub(" ", value).strip()
    return quote if 10 <= len(quote) <= 250 else None


def _meta_description(soup: BeautifulSoup) -> str | None:
    tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    if not isinstance(tag, Tag):
        return None
    content = tag.get("content")
    return _valid_quote(content) if isinstance(content, str) else None


def _matching_texts(container: Tag) -> list[str]:
    candidates = []
    for element in container.find_all(["p", "li", "div"]):
        text = _text(element)
        if WATER_OR_SUN_PATTERN.search(text) and len(text) <= 250:
            candidates.append(text)
    return candidates


def _sentences_with_water_or_sun(text: str) -> list[str]:
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", text)
        if WATER_OR_SUN_PATTERN.search(sentence)
    ]


def _rhs_cultivation_quotes(soup: BeautifulSoup) -> list[str]:
    quotes = []
    for heading in soup.find_all(re.compile(r"^h[1-6]$")):
        if "cultivation" not in _text(heading).casefold():
            continue
        section = heading.find_parent("section") or heading.parent
        if not isinstance(section, Tag):
            continue
        quotes.extend(_matching_texts(section))
    return quotes


def extract_quote(url: str, html: str) -> str | None:
    """Extract a short watering or light quote using the source's page layout."""
    host = (urlparse(url).hostname or "").casefold()
    soup = BeautifulSoup(html, "html.parser")
    candidates: list[str] = []

    if host.endswith("plants.ces.ncsu.edu"):
        meta = _meta_description(soup)
        if meta:
            return meta
        attributes = soup.find("div", class_="plant-attributes")
        if isinstance(attributes, Tag):
            candidates.extend(_matching_texts(attributes))
    elif host.endswith("missouribotanicalgarden.org"):
        for class_name in ("plant-detail", "plant-info"):
            container = soup.find("div", class_=class_name)
            if isinstance(container, Tag):
                for text in _matching_texts(container):
                    candidates.extend(_sentences_with_water_or_sun(text))
    elif host.endswith("rhs.org.uk"):
        candidates.extend(_rhs_cultivation_quotes(soup))
    elif host.endswith("pfaf.org"):
        table = soup.find("table", class_="plant-table")
        if isinstance(table, Tag):
            for row in table.find_all("tr"):
                cells = row.find_all(["th", "td"], recursive=False)
                if cells and re.search(
                    r"\b(?:water|sun)\b", _text(cells[0]), re.IGNORECASE
                ):
                    candidates.append(_text(row))
        else:
            cultivation = soup.find(id=re.compile(r"cultivation", re.IGNORECASE))
            if isinstance(cultivation, Tag):
                candidates.extend(
                    _sentences_with_water_or_sun(_text(cultivation))
                )
    elif host.endswith("powo.science.kew.org"):
        meta = _meta_description(soup)
        if meta:
            return meta

    for candidate in candidates:
        quote = _valid_quote(candidate)
        if quote:
            return quote
    return None


def _fetch_quote(client: httpx.Client, plant: dict[str, Any]) -> str | None:
    try:
        response = client.get(plant["source_url"])
        response.raise_for_status()
    except httpx.HTTPError:
        return None
    return extract_quote(plant["source_url"], response.text)


def main() -> None:
    plants = json.loads(PLANTS_PATH.read_text(encoding="utf-8"))
    if not isinstance(plants, list):
        raise ValueError("new_plants.json must contain a list of plants.")

    hydrated: list[dict[str, Any]] = []
    skipped = 0
    with httpx.Client(
        timeout=REQUEST_TIMEOUT_SECONDS,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    ) as client:
        for index, plant in enumerate(plants):
            if not isinstance(plant, dict):
                raise ValueError(f"Plant {index + 1} must be a JSON object.")
            quote = _fetch_quote(client, plant)
            if quote is None:
                print(f"[SKIP] {plant.get('latin_name', 'unknown')} - could not extract quote")
                skipped += 1
            else:
                plant["source_quote"] = quote
                hydrated.append(plant)
            if index < len(plants) - 1:
                time.sleep(REQUEST_DELAY_SECONDS)

    PLANTS_PATH.write_text(
        json.dumps(hydrated, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Hydrated {len(hydrated)} plant quotes; skipped {skipped}.")


if __name__ == "__main__":
    main()
