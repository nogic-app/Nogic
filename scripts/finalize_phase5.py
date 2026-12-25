"""Finalize Phase 5: clear learned corpus, verify subconscious disabled, verify hardening code."""
import json
import sqlite3
from pathlib import Path

print("=" * 60)
print("PHASE 5 FINALIZATION")
print("=" * 60)

# 1. Clear learned QAs (4 clean ones from Phase D, but ship with empty)
learned_path = Path("backend/data/nogic_la_dynamic_qa.json")
if learned_path.exists():
    data = json.load(learned_path.open(encoding="utf-8"))
    print(f"Learned QAs before: {len(data)}")
    json.dump([], learned_path.open("w", encoding="utf-8"), ensure_ascii=False)
    print("Learned QAs after:  0 (cleared for deterministic ship state)")

# 2. Verify subconscious disabled in DB
db_path = Path("backend/nogic.db")
if not db_path.exists():
    print("[ERROR] nogic.db not found")
    raise SystemExit(1)

conn = sqlite3.connect(str(db_path))
try:
    row = conn.execute(
        "SELECT value FROM settings WHERE key = 'enable_subconscious'"
    ).fetchone()
    current = row[0] if row else None
    print(f"enable_subconscious = {current}")

    if current != "false":
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            ("enable_subconscious", "false"),
        )
        conn.commit()
        print("Set enable_subconscious = 'false' (was not false)")
    else:
        print("Already disabled — no change")
finally:
    conn.close()

# 3. Verify hardening code is present in subconscious.py
sub_path = Path("backend/subconscious.py")
content = sub_path.read_text(encoding="utf-8")

checks = {
    "_bounded_generate OR inline timeouts": (
    "_bounded_generate" in content
    or ("ThreadPoolExecutor" in content and "future.result(timeout=" in content)
),
    "_check_topic_purity (contamination guard)": "_check_topic_purity" in content,
    "topic grouping (isolated selection)": "topics[" in content or "defaultdict" in content,
    "1-5 judge (score threshold)": "score" in content.lower() and "reasoning" in content.lower(),
    "semantic dedup": "cosine" in content.lower() or "embedding" in content.lower(),
    "encoding check": "ufffd" in content.lower() or "\\ufffd" in content or "replacement" in content.lower(),
    "cycle timeout": "timeout" in content.lower(),
}

print("\nHardening code present:")
all_ok = True
for label, present in checks.items():
    mark = "[OK]" if present else "[MISSING]"
    print(f"  {mark:12s} {label}")
    if not present:
        all_ok = False

# 4. Final verdict
print("\n" + "=" * 60)
print("VERDICT")
print("=" * 60)
print(f"Learned corpus empty:  {len(json.load(learned_path.open(encoding='utf-8'))) == 0}")
print(f"Subconscious disabled: {current == 'false' or current == None}")
print(f"Hardening complete:    {all_ok}")
print()
if all_ok and len(json.load(learned_path.open(encoding='utf-8'))) == 0:
    print("READY FOR PHASE 6 — ship V1.3 with subconscious disabled")
else:
    print("NOT READY — investigate missing items above")