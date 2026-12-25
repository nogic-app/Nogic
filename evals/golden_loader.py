"""Load and select golden eval cases."""

import json
from pathlib import Path
from typing import Any

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
CATEGORIES = (
    "law_rag",
    "plant_rag",
    "la_knowledge",
    "documents",
    "routing",
    "external_apis",
    "edge_cases",
)
PACKS = ("universal", "data_dependent", "all")


def load_tests(
    category: str | None, test_id: str | None, pack: str = "all"
) -> list[dict[str, Any]]:
    if pack not in PACKS:
        raise ValueError(f"Unknown eval pack {pack!r}")
    files = (
        [GOLDEN_DIR / f"{category}.json"]
        if category
        else sorted(GOLDEN_DIR.glob("*.json"))
    )
    tests: list[dict[str, Any]] = []
    for path in files:
        if not path.is_file():
            raise FileNotFoundError(f"Golden eval file not found: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise TypeError(f"{path} must contain a JSON array")
        for test in data:
            if (
                not isinstance(test, dict)
                or not test.get("id")
                or not isinstance(test.get("prompt"), str)
            ):
                raise ValueError(
                    f"Every entry in {path.name} needs id and string prompt fields"
                )
            if test.get("category") != path.stem:
                raise ValueError(f"{test.get('id')} category must be {path.stem!r}")
            test_pack = test.get("pack", "universal")
            if not isinstance(test_pack, str) or test_pack not in (
                "universal",
                "data_dependent",
            ):
                raise ValueError(f"{test.get('id')} has invalid pack {test_pack!r}")
            test["pack"] = test_pack
            if not isinstance(test.get("modes"), dict) or not isinstance(
                test.get("expected"), dict
            ):
                raise TypeError(f"{test.get('id')} needs modes and expected objects")
            requires = test.get("requires", [])
            if not isinstance(requires, list) or any(
                not isinstance(requirement, str)
                or requirement
                not in {
                    "law_library",
                    "loi_22_07",
                    "plant_table",
                    "la_corpus",
                    "internet",
                    "scout_model",
                    "architect_model",
                }
                for requirement in requires
            ):
                raise ValueError(f"{test.get('id')} has invalid requires values")
            tests.append(test)
    if pack != "all":
        tests = [test for test in tests if test["pack"] == pack]
    if test_id:
        tests = [test for test in tests if test["id"] == test_id]
        if not tests:
            raise ValueError(f"No golden eval found with id {test_id!r}")
        if len(tests) > 1:
            raise ValueError(f"Eval id {test_id!r} is not unique")
    return tests


def quick_selection(
    tests: list[dict[str, Any]], limit: int = 10
) -> list[dict[str, Any]]:
    categories: dict[str, list[dict[str, Any]]] = {}
    for test in tests:
        categories.setdefault(test["category"], []).append(test)
    selected: list[dict[str, Any]] = []
    while len(selected) < limit and any(categories.values()):
        for category_tests in categories.values():
            if category_tests and len(selected) < limit:
                selected.append(category_tests.pop(0))
    return selected
