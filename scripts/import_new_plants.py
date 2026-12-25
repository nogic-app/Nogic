"""Append validated, unique plants from backend/data/new_plants.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PLANTS_PATH = ROOT / "backend" / "data" / "plants.json"
NEW_PLANTS_PATH = ROOT / "backend" / "data" / "new_plants.json"
REQUIRED_FIELDS = (
    "latin_name",
    "common_name",
    "water_need",
    "sun_exposure",
    "source_url",
    "source_quote",
    "native_to_morocco",
)
TEXT_FIELDS = (
    "latin_name",
    "common_name",
    "water_need",
    "sun_exposure",
    "source_url",
    "source_quote",
)


def _validate(plants: Any) -> list[dict[str, Any]]:
    if not isinstance(plants, list):
        raise ValueError("new_plants.json must contain a list of plants.")
    errors: list[str] = []
    for index, plant in enumerate(plants, start=1):
        if not isinstance(plant, dict):
            errors.append(f"Plant {index} must be a JSON object.")
            continue
        missing = [field for field in REQUIRED_FIELDS if field not in plant]
        if missing:
            errors.append(
                f"Plant {index} is missing: {', '.join(missing)}."
            )
            continue
        for field in TEXT_FIELDS:
            if not isinstance(plant[field], str) or not plant[field].strip():
                errors.append(f"Plant {index} has an empty or invalid {field}.")
        if not isinstance(plant["native_to_morocco"], bool):
            errors.append(
                f"Plant {index} must have a boolean native_to_morocco value."
            )
        if "verified" in plant and not isinstance(plant["verified"], bool):
            errors.append(f"Plant {index} has an invalid verified value.")
    if errors:
        raise ValueError("Invalid new plant data:\n- " + "\n- ".join(errors))
    return plants


def _next_id(plants: list[dict[str, Any]]) -> int:
    numbers = []
    for plant in plants:
        plant_id = plant.get("id")
        if isinstance(plant_id, str) and plant_id.startswith("pl_"):
            suffix = plant_id[3:]
            if suffix.isdigit():
                numbers.append(int(suffix))
    return max(numbers, default=0) + 1


def main() -> None:
    existing = json.loads(PLANTS_PATH.read_text(encoding="utf-8"))
    if not isinstance(existing, list) or not all(
        isinstance(plant, dict) for plant in existing
    ):
        raise ValueError("plants.json must contain a list of plant objects.")
    new_plants = _validate(
        json.loads(NEW_PLANTS_PATH.read_text(encoding="utf-8"))
    )

    known_names = {
        str(plant.get("latin_name", "")).strip().casefold()
        for plant in existing
    }
    next_id = _next_id(existing)
    added = 0
    skipped = 0
    for plant in new_plants:
        latin_name = plant["latin_name"].strip()
        normalized_name = latin_name.casefold()
        if normalized_name in known_names:
            skipped += 1
            continue
        new_plant = dict(plant)
        new_plant["id"] = f"pl_{next_id:02d}"
        new_plant.setdefault("verified", False)
        existing.append(new_plant)
        known_names.add(normalized_name)
        next_id += 1
        added += 1

    PLANTS_PATH.write_text(
        json.dumps(existing, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Added {added} plants; skipped {skipped} duplicate(s).")


if __name__ == "__main__":
    main()
