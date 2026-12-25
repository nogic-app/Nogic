"""Validate and install a translated Nogic locale JSON file."""

from __future__ import annotations

import argparse
from copy import deepcopy
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LOCALE_DIR = ROOT / "Nogic" / "src" / "locales"
SOURCE_FILE = LOCALE_DIR / "en.json"
TARGET_LANGUAGES = (
    "zh",
    "de",
    "tr",
    "ru",
    "it",
    "id",
    "hi",
    "fa",
    "ja",
    "ko",
    "nl",
    "pl",
    "vi",
)


def _leaf_paths(value: dict[str, Any], prefix: str = "") -> list[str]:
    paths: list[str] = []
    for key, child in value.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(child, dict):
            paths.extend(_leaf_paths(child, path))
        else:
            paths.append(path)
    return paths


def _validate(source: dict[str, Any], translated: Any) -> tuple[list[str], list[str]]:
    missing: list[str] = []
    invalid: list[str] = []

    def visit(source_node: dict[str, Any], translated_node: Any, prefix: str) -> None:
        for key, source_value in source_node.items():
            path = f"{prefix}.{key}" if prefix else key
            if not isinstance(translated_node, dict) or key not in translated_node:
                missing.extend(
                    _leaf_paths(source_value, path)
                    if isinstance(source_value, dict)
                    else [path]
                )
                continue
            translated_value = translated_node[key]
            if isinstance(source_value, dict):
                if isinstance(translated_value, dict):
                    visit(source_value, translated_value, path)
                else:
                    missing.extend(_leaf_paths(source_value, path))
            elif not isinstance(translated_value, str):
                invalid.append(path)

    visit(source, translated, "")
    return missing, invalid


def _fill_missing(source: dict[str, Any], translated: dict[str, Any]) -> int:
    filled = 0
    for key, source_value in source.items():
        if key not in translated:
            translated[key] = deepcopy(source_value)
            filled += len(_leaf_paths(source_value)) if isinstance(source_value, dict) else 1
        elif isinstance(source_value, dict) and isinstance(translated[key], dict):
            filled += _fill_missing(source_value, translated[key])
    return filled


def validate_all(fill_missing: bool = False) -> int:
    try:
        source = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        print(f"Could not read source locale {SOURCE_FILE}: {error}", file=sys.stderr)
        return 2
    if not isinstance(source, dict):
        print(f"Source locale is not a JSON object: {SOURCE_FILE}", file=sys.stderr)
        return 2

    source_key_count = len(_leaf_paths(source))
    locale_files = sorted(LOCALE_DIR.glob("*.json"), key=lambda path: path.name.casefold())
    fully_translated = 0
    missing_locales = 0
    error_locales = 0

    for locale_file in locale_files:
        try:
            translated = json.loads(locale_file.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            print(f"❌ {locale_file.name} — invalid JSON: {error}")
            error_locales += 1
            continue
        if not isinstance(translated, dict):
            print(f"❌ {locale_file.name} — invalid locale data: expected a JSON object")
            error_locales += 1
            continue

        missing, invalid = _validate(source, translated)
        filled = 0
        if missing and fill_missing:
            filled = _fill_missing(source, translated)
            if filled:
                try:
                    locale_file.write_text(
                        json.dumps(translated, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                except OSError as error:
                    print(f"❌ {locale_file.name} — could not save filled locale: {error}")
                    error_locales += 1
                    continue
                missing, invalid = _validate(source, translated)

        valid_key_count = source_key_count - len(missing) - len(invalid)
        if invalid:
            details = json.dumps(invalid, ensure_ascii=False)
            if missing:
                details += f"; MISSING: {json.dumps(missing, ensure_ascii=False)}"
            print(
                f"❌ {locale_file.name} — {valid_key_count}/{source_key_count} keys, "
                f"INVALID VALUES: {details}"
            )
            error_locales += 1
            if missing:
                missing_locales += 1
        elif missing:
            details = json.dumps(missing, ensure_ascii=False)
            print(
                f"⚠️ {locale_file.name} — {valid_key_count}/{source_key_count} keys, "
                f"MISSING: {details}"
            )
            missing_locales += 1
        else:
            suffix = f" (filled {filled} from en.json)" if filled else ""
            print(
                f"✅ {locale_file.name} — {source_key_count}/{source_key_count} "
                f"keys, valid JSON{suffix}"
            )
            fully_translated += 1

    print(
        f"{fully_translated} of {len(locale_files)} locales fully translated, "
        f"{missing_locales} have missing keys, {error_locales} have errors."
    )
    return 1 if missing_locales or error_locales else 0


def merge_translation(language: str, translation_file: Path) -> int:
    if language not in TARGET_LANGUAGES:
        print(
            f"Unsupported target language {language!r}. "
            f"Choose one of: {', '.join(TARGET_LANGUAGES)}",
            file=sys.stderr,
        )
        return 2
    try:
        source = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
        translated = json.loads(
            translation_file.read_text(encoding="utf-8-sig")
        )
    except (OSError, json.JSONDecodeError) as error:
        print(f"Could not read translation input: {error}", file=sys.stderr)
        return 2
    if not isinstance(source, dict):
        print(f"Source locale is not a JSON object: {SOURCE_FILE}", file=sys.stderr)
        return 2

    missing, invalid = _validate(source, translated)
    if missing or invalid:
        if missing:
            print(f"Missing {len(missing)} translation key(s):")
            for key in missing:
                print(f"  - {key}")
        if invalid:
            print("Translation values must be strings for these key(s):")
            for key in invalid:
                print(f"  - {key}")
        return 1

    output_file = LOCALE_DIR / f"{language}.json"
    output_file.write_text(
        json.dumps(translated, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Saved {language} translation to {output_file}")
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="Validate and merge Nogic locale translations."
    )
    parser.add_argument(
        "--validate-all",
        action="store_true",
        help="Validate every locale JSON file against en.json.",
    )
    parser.add_argument(
        "--fill-missing",
        action="store_true",
        help="Copy English values for missing keys (requires --validate-all).",
    )
    parser.add_argument("language", nargs="?", help="Target language code, e.g. zh")
    parser.add_argument(
        "translation_json",
        nargs="?",
        type=Path,
        help="Generated translation JSON",
    )
    args = parser.parse_args()
    if args.fill_missing and not args.validate_all:
        parser.error("--fill-missing requires --validate-all")
    if args.validate_all:
        return validate_all(fill_missing=args.fill_missing)
    if not args.language or not args.translation_json:
        parser.print_help()
        print("\nTip: use --validate-all to check all locales at once.")
        return 2
    return merge_translation(args.language, args.translation_json)


if __name__ == "__main__":
    raise SystemExit(main())
