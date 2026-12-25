"""
Robust JSON sanitizer for raw AI corpus files.
Handles: multiple concatenated arrays `[...][...]`, stray periods,
trailing commas, BOM, and other common LLM output artifacts.
"""

import json
from pathlib import Path


def load_multi_json(path: Path) -> list:
    """Load a file that may contain multiple JSON values using raw_decode."""
    content = path.read_text(encoding="utf-8-sig").strip()
    decoder = json.JSONDecoder()
    results = []
    idx = 0
    n = len(content)
    
    while idx < n:
        # Skip whitespace, commas, periods, and other junk between values
        while idx < n and content[idx] in " \n\r\t,.;":
            idx += 1
        if idx >= n:
            break
        
        # Find next JSON value starting at `[` or `{`
        if content[idx] not in "[{":
            idx += 1
            continue
        
        try:
            obj, end = decoder.raw_decode(content, idx)
            if isinstance(obj, list):
                results.extend(obj)
            elif isinstance(obj, dict):
                results.append(obj)
            idx = end
        except json.JSONDecodeError as e:
            print(f"  [WARN] Skipping malformed value at char {idx}: {e}")
            idx += 1
    
    return results


def sanitize_file(path: Path) -> int:
    print(f"[FIX] {path.name}")
    rules = load_multi_json(path)
    if not rules:
        print("  [SKIP] No valid JSON values found.")
        return 0
    path.write_text(
        json.dumps(rules, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    print(f"  [OK] {len(rules)} entries written to single array.")
    return len(rules)


def main():
    roots = [
        Path("backend/data/raw_ai_knowledge"),
        Path("backend/data/raw_ai_qa"),
    ]
    total = 0
    count = 0
    for root in roots:
        if not root.exists():
            print(f"[INFO] Skipping {root} (does not exist).")
            continue
        for path in sorted(root.glob("*.json")):
            total += sanitize_file(path)
            count += 1
    print(f"\n[DONE] Fixed {count} files, {total} total entries.")


if __name__ == "__main__":
    main()