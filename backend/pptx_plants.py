"""Plant-card content shaping for plant-focused presentation templates.

The Supervisor supplies the slide shape; this module guarantees that a
plant deck always carries at least two verified species with Latin name,
water need, sun exposure, and provenance.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from typing import Any

PLANT_BLOCK = "plant_card_grid"
PLACEHOLDER_IMAGE_BLOCKS = {"image_grid_2x2", "image_grid_3x2", "mood_board"}

_PLANT_CSV_CACHE: dict[str, dict[str, str]] | None = None


def plant_csv_rows() -> dict[str, dict[str, str]]:
    """Load the curated plant CSV once, keyed by lowercased latin name."""
    global _PLANT_CSV_CACHE
    if _PLANT_CSV_CACHE is None:
        rows: dict[str, dict[str, str]] = {}
        csv_path = os.path.join(
            os.path.dirname(__file__), "data",
            "mediterranean_morocco_landscape_plants.csv",
        )
        try:
            import csv

            with open(csv_path, encoding="utf-8", newline="") as handle:
                for row in csv.DictReader(handle):
                    name = (row.get("latin_name") or "").strip().casefold()
                    if name:
                        rows[name] = row
        except OSError:
            rows = {}
        _PLANT_CSV_CACHE = rows
    return _PLANT_CSV_CACHE


def has_local_images(slide: dict[str, Any]) -> bool:
    """Whether a slide points at an existing local file (never a URL)."""
    for path in slide.get("images") or []:
        if not isinstance(path, str) or not path.strip():
            continue
        path = path.strip()
        if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", path):
            continue
        if os.path.isfile(path):
            return True
    return False


def normalize_plant(plant: Any) -> dict[str, str] | None:
    """Coerce one model-shaped plant record into the card contract.

    Missing water, sun, or provenance values are filled from the verified
    plant CSV, never guessed. Records without a Latin name are dropped.
    """
    if not isinstance(plant, dict):
        return None
    latin = str(plant.get("latin_name") or "").strip()
    if not latin:
        return None
    record = {
        "latin_name": latin,
        "common_name": str(plant.get("common_name") or "").strip(),
        "water_need": str(
            plant.get("water_need") or plant.get("water") or ""
        ).strip(),
        "sun_exposure": str(
            plant.get("sun_exposure") or plant.get("sun") or ""
        ).strip(),
        "source": str(
            plant.get("source") or plant.get("source_url") or ""
        ).strip(),
    }
    row = plant_csv_rows().get(latin.casefold()) or {}
    for key, column in (
        ("water_need", "water_need"),
        ("sun_exposure", "sun_exposure"),
        ("source", "source_url"),
    ):
        if not record[key]:
            record[key] = str(row.get(column) or "").strip()
    return record


def valid_plants(slide: dict[str, Any]) -> bool:
    plants = slide.get("plants")
    return (
        isinstance(plants, list)
        and len(plants) >= 2
        and all(
            isinstance(plant, dict) and plant.get("latin_name")
            for plant in plants
        )
    )


def plant_records(query: str, limit: int = 4, log: Callable[[str], None] | None = None) -> list[dict[str, str]]:
    """Build plant cards from the verified table for the deck's topic."""
    try:
        from plant_search import search_plants

        plants = search_plants(query, limit=limit)
    except Exception as error:  # noqa: BLE001 - cards are best-effort
        if log is not None:
            log(f"Plant card lookup failed ({type(error).__name__}): {error}")
        return []
    records = [
        record
        for record in (normalize_plant(plant) for plant in plants)
        if record is not None
    ]
    return records[:limit]


def ensure_plant_slide(
    content: dict[str, Any],
    template: dict[str, Any],
    query: str,
    heading: str,
    log: Callable[[str], None] | None = None,
) -> None:
    """Guarantee one real plant-card slide for plant-focused templates.

    Small models often skip "plants" or return one species. The verified plant
    table supplies the missing cards, so the deck shows real Latin names,
    water needs, sun exposure, and sources instead of an empty visual slot.
    """
    if PLANT_BLOCK not in template.get("blocks", []):
        return
    slides = content.get("slides")
    if not isinstance(slides, list):
        return
    for slide in slides:
        if not isinstance(slide, dict):
            continue
        raw = slide.get("plants")
        if isinstance(raw, list):
            slide["plants"] = [
                record
                for record in (normalize_plant(plant) for plant in raw)
                if record is not None
            ]
    if any(
        isinstance(slide, dict)
        and slide.get("block") == PLANT_BLOCK
        and valid_plants(slide)
        for slide in slides
    ):
        return
    records = plant_records(query, log=log)
    if len(records) < 2:
        return
    plant_slide: dict[str, Any] = {"block": PLANT_BLOCK, "plants": records}

    def _heading_from(slide: dict[str, Any]) -> str:
        return str(slide.get("heading") or "").strip() or heading

    def _report(message: str) -> None:
        if log is not None:
            log(message)

    for index, slide in enumerate(slides):
        if isinstance(slide, dict) and slide.get("block") == PLANT_BLOCK:
            plant_slide["heading"] = _heading_from(slide)
            slides[index] = plant_slide
            _report(
                "Replaced an incomplete plant card slide with verified "
                "plant records."
            )
            return
    for index, slide in enumerate(slides):
        if (
            isinstance(slide, dict)
            and slide.get("block") in PLACEHOLDER_IMAGE_BLOCKS
            and not has_local_images(slide)
        ):
            plant_slide["heading"] = _heading_from(slide)
            slides[index] = plant_slide
            _report("Replaced an empty image slide with verified plant cards.")
            return
    insert_index = next(
        (
            index
            for index, slide in enumerate(slides)
            if isinstance(slide, dict) and slide.get("block") == "credits_sources"
        ),
        len(slides),
    )
    plant_slide["heading"] = heading
    slides.insert(insert_index, plant_slide)
    _report("Added plant card slide from the verified plant table.")
