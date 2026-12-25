"""Verify eval files: counts, unique ids, schema sanity."""
import json
import glob
import os
from collections import Counter

EVALS_DIR = "evals/golden"

def main():
    files = sorted(glob.glob(f"{EVALS_DIR}/*.json"))
    if not files:
        print(f"No .json files found in {EVALS_DIR}/")
        return

    total = 0
    all_ids = []
    problems = []

    for f in files:
        name = os.path.basename(f)
        try:
            with open(f, encoding="utf-8") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as e:
            print(f"{name:30s} INVALID JSON: {e}")
            problems.append(f"{name}: invalid JSON")
            continue

        if not isinstance(data, list):
            print(f"{name:30s} NOT AN ARRAY (got {type(data).__name__})")
            problems.append(f"{name}: not an array")
            continue

        ids = [t.get("id") for t in data if isinstance(t, dict)]
        dups = [k for k, v in Counter(ids).items() if v > 1]
        missing_id = sum(1 for t in data if not isinstance(t, dict) or "id" not in t)

        status = "OK" if not dups and missing_id == 0 else "ISSUES"
        print(f"{name:30s} {len(data):4d} tests  [{status}]")
        if dups:
            print(f"  -> duplicate ids: {dups[:5]}{'...' if len(dups) > 5 else ''}")
            problems.append(f"{name}: {len(dups)} duplicate ids")
        if missing_id:
            print(f"  -> {missing_id} tests missing 'id'")
            problems.append(f"{name}: {missing_id} missing id")

        total += len(data)
        all_ids.extend(ids)

    print(f"{'TOTAL':30s} {total:4d} tests")

    expected = {
        "documents.json": 60,
        "edge_cases.json": 40,
        "external_apis.json": 20,
        "la_knowledge.json": 80,
        "law_rag.json": 80,
        "plant_rag.json": 80,
        "routing.json": 40,
    }
    print("\nExpected vs actual:")
    for name, want in expected.items():
        got = next((len(json.load(open(f, encoding="utf-8")))
                    for f in files if os.path.basename(f) == name), 0)
        mark = "OK" if got == want else "MISMATCH"
        print(f"  {name:25s} expected {want:3d}, got {got:3d}  [{mark}]")

    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems:
            print(f"  - {p}")
    else:
        print("\nAll checks passed.")

if __name__ == "__main__":
    main()