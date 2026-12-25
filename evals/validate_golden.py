"""Validate every golden eval JSON file before running the suite."""

import json
from pathlib import Path
from typing import Any

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
SUPPORTED_TYPES = frozenset(
    {
        "citation",
        "refusal",
        "content_match",
        "file_generated",
        "worker_routed",
        "api_response",
    }
)
ALLOWED_MODES = frozenset({"think", "web", "deep_think", "skill"})


def _add(problems: dict[str, list[str]], filename: str, message: str) -> None:
    problems.setdefault(filename, []).append(message)


def validate_golden(
    golden_dir: Path = GOLDEN_DIR,
) -> dict[str, list[str]]:
    """Return validation problems grouped by golden filename."""
    problems: dict[str, list[str]] = {}
    seen_ids: dict[str, str] = {}
    for path in sorted(golden_dir.glob("*.json")):
        filename = path.name
        try:
            data: Any = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            _add(problems, filename, f"invalid JSON: {error}")
            continue
        if not isinstance(data, list):
            _add(problems, filename, "root must be a JSON array")
            continue
        for index, test in enumerate(data, 1):
            if not isinstance(test, dict):
                _add(problems, filename, f"test #{index}: must be a JSON object")
                continue
            test_id = test.get("id")
            if not isinstance(test_id, str) or not test_id.strip():
                label = f"test #{index}"
                _add(problems, filename, f"{label}: missing id")
            else:
                label = test_id
                if test_id in seen_ids:
                    _add(
                        problems,
                        filename,
                        f"{label}: duplicate id (also in {seen_ids[test_id]})",
                    )
                else:
                    seen_ids[test_id] = filename

            category = test.get("category")
            if not isinstance(category, str) or not category.strip():
                _add(problems, filename, f"{label}: missing category")
            elif category != path.stem:
                _add(
                    problems,
                    filename,
                    f"{label}: category {category!r} does not match "
                    f"file {path.stem!r}",
                )

            pack = test.get("pack", "universal")
            if not isinstance(pack, str) or pack not in (
                "universal",
                "data_dependent",
            ):
                _add(problems, filename, f"{label}: invalid pack {pack!r}")

            skip_for_models = test.get("skip_for_models", [])
            if not isinstance(skip_for_models, list) or any(
                not isinstance(model, str) or not model.strip()
                for model in skip_for_models
            ):
                _add(
                    problems,
                    filename,
                    f"{label}: skip_for_models must be an array of non-empty strings",
                )

            expected = test.get("expected")
            if not isinstance(expected, dict):
                _add(problems, filename, f"{label}: missing expected object")
            else:
                kind = expected.get("type")
                if not isinstance(kind, str) or kind not in SUPPORTED_TYPES:
                    _add(
                        problems,
                        filename,
                        f"{label}: unsupported expected.type {kind!r}",
                    )

            modes = test.get("modes")
            if not isinstance(modes, dict):
                _add(problems, filename, f"{label}: missing modes object")
            else:
                unknown = sorted(set(modes) - ALLOWED_MODES)
                if unknown:
                    _add(
                        problems,
                        filename,
                        f"{label}: unsupported modes: {', '.join(unknown)}",
                    )
    return problems


def format_problems(problems: dict[str, list[str]]) -> str:
    """Render problems grouped by filename."""
    lines: list[str] = []
    for filename in sorted(problems):
        lines.append(f"{filename}:")
        lines.extend(f"  - {problem}" for problem in problems[filename])
    return "\n".join(lines)


def main() -> int:
    """Print validation results and return 0 when every test is valid."""
    problems = validate_golden()
    if not problems:
        print("All tests valid.")
        return 0
    print(format_problems(problems))
    count = sum(len(items) for items in problems.values())
    print(f"\n{count} problem(s) found in {len(problems)} file(s).")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
