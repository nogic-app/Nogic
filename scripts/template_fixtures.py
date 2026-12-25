"""Dummy content shared by the named-template size checks.

The fixtures are deliberately plain: they exercise every block the five named
PDF, Word, and PPTX templates advertise without calling a model or the network.
"""

from __future__ import annotations

import json
from typing import Any

from template_registry import TEMPLATE_DIR


def _plant_records() -> list[dict[str, str]]:
    return [
        {
            "latin_name": "Rosmarinus officinalis",
            "common_name": "Rosemary",
            "water_need": "Low",
            "sun_exposure": "Full sun",
            "source": "https://powo.science.kew.org/rosmarinus",
        },
        {
            "latin_name": "Olea europaea",
            "common_name": "Olive",
            "water_need": "Low",
            "sun_exposure": "Full sun",
            "source": "https://powo.science.kew.org/olea",
        },
    ]


def memo_messages() -> list[dict[str, Any]]:
    """Conversation used for every PDF and Word fixture."""
    return [
        {
            "role": "user",
            "content": "What setback applies to a 3-storey building in Rabat, and "
            "which plants suit a dry slope?",
            "created_at": "2026-11-17T09:15:00",
        },
        {
            "role": "assistant",
            "content": (
                "## Legal Constraints\n\n"
                "Loi 12.90, art. 46 sets the setback at 10 m from the public "
                "right-of-way and 5 m from neighbouring parcels.\n\n"
                "## Recommendations\n\n"
                "- Keep the 10 m setback along the street frontage.\n"
                "- Plant the dry slope with low-water species.\n"
                "- Schedule irrigation for the first two summers only.\n\n"
                "## Plant Palette\n\n"
                "- Rosmarinus officinalis: low water, full sun.\n"
                "- Olea europaea: low water, full sun.\n\n"
                "## Site Context\n\n"
                "The parcel slopes south towards the river.\n"
            ),
            "created_at": "2026-11-17T09:16:00",
            "sources": [
                {
                    "law_name": "Loi 12.90",
                    "article_num": "46",
                    "page_num": 17,
                    "country": "MA",
                    "publication": "Bulletin Officiel",
                },
                {
                    "law_name": "Loi 12.90",
                    "article_num": "19",
                    "page_num": 8,
                    "country": "MA",
                    "publication": "Bulletin Officiel",
                },
            ],
            "plant_data": _plant_records(),
            "site_data": {
                "display_name": "Rabat, Agdal",
                "lat": 34.0084,
                "lon": -6.8498,
                "type": "residential parcel",
                "plants": "Olive, rosemary, lavender",
                "water": "Low irrigation demand",
                "notes": "Gently sloping south parcel near the river.",
            },
        },
    ]


_SLIDES: dict[str, dict[str, Any]] = {
    "title": {
        "block": "title",
        "heading": "Rabat Riverside Masterplan",
        "subheading": "Concept deck - template size fixture",
    },
    "section_divider": {
        "block": "section_divider",
        "heading": "Where the site meets the river",
        "subtitle": "Constraints, planting, and next steps",
    },
    "hero_image_left": {
        "block": "hero_image_left",
        "heading": "The river edge",
        "body": "A planted buffer between the parcel and the water.",
    },
    "hero_image_right": {
        "block": "hero_image_right",
        "heading": "The river edge",
        "body": "A planted buffer between the parcel and the water.",
    },
    "two_column_text": {
        "block": "two_column_text",
        "heading": "Site reading",
        "left_heading": "Constraints",
        "left_body": "10 m setback along the street frontage. 5 m to the "
        "neighbouring parcel. Slope falls south towards the river.",
        "right_heading": "Opportunity",
        "right_body": "A dry south slope suits low-water Mediterranean species "
        "and a narrow infiltration strip.",
    },
    "stat_cards": {
        "block": "stat_cards",
        "heading": "At a glance",
        "cards": [
            {"value": "10 m", "label": "Street setback"},
            {"value": "5 m", "label": "Side setback"},
            {"value": "72%", "label": "Plant cover"},
        ],
    },
    "chart_left_bullets_right": {
        "block": "chart_left_bullets_right",
        "heading": "Water demand by zone",
        "bullets": ["Zone A: 1.5 L/m2/day", "Zone B: 2.0 L/m2/day"],
        "chart_spec": {
            "type": "bar",
            "title": "Water demand",
            "data": {"labels": ["Zone A", "Zone B"], "values": [1.5, 2.0]},
        },
    },
    "chart_right_bullets_left": {
        "block": "chart_right_bullets_left",
        "heading": "Water demand by zone",
        "bullets": ["Zone A: 1.5 L/m2/day", "Zone B: 2.0 L/m2/day"],
        "chart_spec": {
            "type": "bar",
            "title": "Water demand",
            "data": {"labels": ["Zone A", "Zone B"], "values": [1.5, 2.0]},
        },
    },
    "full_width_chart": {
        "block": "full_width_chart",
        "heading": "Water demand by zone",
        "caption": "Estimated demand from the fixture data.",
        "chart_spec": {
            "type": "bar",
            "title": "Water demand",
            "data": {"labels": ["Zone A", "Zone B"], "values": [1.5, 2.0]},
        },
    },
    "comparison_table": {
        "block": "comparison_table",
        "heading": "Seasonal care",
        "columns": ["Task", "Spring", "Autumn"],
        "rows": [
            {"Task": "Prune", "Spring": "Yes", "Autumn": "Light"},
            {"Task": "Irrigate", "Spring": "Weekly", "Autumn": "None"},
        ],
    },
    "numbered_steps": {
        "block": "numbered_steps",
        "heading": "Maintenance sequence",
        "steps": [
            {"heading": "Inspect", "body": "Walk the site after winter rains."},
            {"heading": "Prune", "body": "Shape rosemary after flowering."},
            {"heading": "Irrigate", "body": "Run drip lines for two summers."},
        ],
    },
    "plant_card_grid": {
        "block": "plant_card_grid",
        "heading": "Plant palette",
        "plants": _plant_records(),
    },
    "credits_sources": {
        "block": "credits_sources",
        "heading": "Credits / Sources",
        "credits": ["Loi 12.90, Bulletin Officiel", "POWO plant database"],
    },
}


def pptx_slides(template_id: str, asset_path: str | None = None) -> list[dict[str, Any]]:
    """Build one slide per block the named template advertises."""
    registry = json.loads((TEMPLATE_DIR / "registry.json").read_text(encoding="utf-8"))
    template = next(item for item in registry["pptx"] if item["id"] == template_id)
    slides: list[dict[str, Any]] = []
    for block in template["blocks"]:
        if block in {"map_full_width", "image_grid_3x2", "mood_board"}:
            images = [asset_path] * 6 if asset_path else []
            slides.append(
                {
                    "block": block,
                    "heading": "Site location",
                    "caption": "Rabat, Agdal",
                    "attribution": "OpenStreetMap contributors",
                    "map": asset_path or "",
                    "images": images,
                    "body": "South-sloping parcel beside the river.",
                }
            )
            continue
        slides.append(json.loads(json.dumps(_SLIDES[block])))
    return slides
