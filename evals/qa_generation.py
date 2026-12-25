"""Shared helpers for deterministic, data-backed eval generation."""

import json
import random
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "backend" / "data"
GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
RNG = random.Random(150)
MODES = {"think": False, "web": False, "deep_think": False}


def load_data(path: Path) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as data_file:
        data = json.load(data_file)
    if not isinstance(data, list) or not data:
        raise ValueError(f"{path} must contain a non-empty JSON array")
    return data


def make_case(
    test_id: str,
    category: str,
    prompt: str,
    requires: list[str],
    expected: dict[str, Any],
    tags: list[str],
    **extra: Any,
) -> dict[str, Any]:
    return {
        "id": test_id,
        "requires": requires,
        "category": category,
        "prompt": prompt,
        "modes": dict(MODES),
        "expected": expected,
        "tags": tags,
        **extra,
    }


def merge_write(category: str, generated: list[dict[str, Any]]) -> None:
    path = GOLDEN_DIR / f"{category}.json"
    existing = []
    if path.exists():
        with open(path, encoding="utf-8") as data_file:
            existing = json.load(data_file)
        if not isinstance(existing, list) or any(
            not isinstance(test, dict) for test in existing
        ):
            raise ValueError(f"{path} must contain a JSON array of test objects")
    generated_ids = {test["id"] for test in generated}
    merged = [test for test in existing if test.get("id") not in generated_ids]
    merged.extend(generated)
    path.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{category}: {len(merged)} tests ({len(generated)} generated)")
