"""Verify law ingestion fix. Dry-run by default. Use --commit to apply."""
import sys
import sqlite3
import shutil
import re
import inspect
from pathlib import Path
from datetime import datetime

commit = "--commit" in sys.argv

DB = Path("backend/nogic.db")
LAWS_DIR = Path("backend/data/laws")

# ============================================================
# STEP 1 — Show current state (always runs)
# ============================================================
print("=" * 80)
print("CURRENT STATE")
print("=" * 80)

if not DB.exists():
    print(f"[FAIL] {DB} not found")
    sys.exit(1)

pdfs = sorted(LAWS_DIR.glob("*.pdf"))
print(f"\nPDFs in {LAWS_DIR}/:")
if not pdfs:
    print(f"  [WARN] no PDFs found")
for p in pdfs:
    size_mb = p.stat().st_size / 1024 / 1024
    print(f"  {p.name} ({size_mb:.1f} MB)")

conn = sqlite3.connect(str(DB))
print(f"\nCurrent law_articles counts:")
current = dict(conn.execute("SELECT law_name, COUNT(*) FROM law_articles GROUP BY law_name").fetchall())
for law, n in sorted(current.items()):
    print(f"  {law!r:35s} {n}")
conn.close()

# ============================================================
# STEP 2 — Show ingest_pdf signature (verify we call it right)
# ============================================================
from law_ingest import ingest_pdf
print(f"\ningest_pdf signature: {inspect.signature(ingest_pdf)}")

# ============================================================
# STEP 3 — Dry run: show the plan, exit
# ============================================================
if not commit:
    print("\n" + "=" * 80)
    print("DRY RUN — no changes made")
    print("=" * 80)
    print("\nTo apply the re-ingest, run:")
    print("  python scripts/law_verify_ingest.py --commit")
    print("\nThis will:")
    print("  1. Back up backend/nogic.db")
    print("  2. Delete ALL law_articles and law_article_hashes")
    print("  3. Re-ingest each PDF")
    print("  4. Print before/after counts")
    print("\nIf results look wrong, rollback with:")
    print("  Copy-Item 'backend/nogic.db.before-ingest-test' 'backend/nogic.db' -Force")
    sys.exit(0)

# ============================================================
# STEP 4 — Commit path: backup, clear, re-ingest
# ============================================================
print("\n" + "=" * 80)
print("APPLYING RE-INGEST")
print("=" * 80)

backup = DB.with_name("nogic.db.before-ingest-test")
if not backup.exists():
    shutil.copy2(DB, backup)
    print(f"Backed up DB to: {backup}")
else:
    print(f"Using existing backup at: {backup}")

conn = sqlite3.connect(str(DB))
before = dict(conn.execute("SELECT law_name, COUNT(*) FROM law_articles GROUP BY law_name").fetchall())
total_before = sum(before.values())
conn.execute("DELETE FROM law_articles")
conn.execute("DELETE FROM law_article_hashes")
conn.commit()
conn.close()
print(f"Cleared {total_before} article rows")

# Normalize law_name: strip repeated "Loi " then add one
def normalize_name(name: str) -> str:
    name = name.strip()
    while re.match(r"^\s*loi\b", name, re.I):
        name = re.sub(r"^\s*loi\b\s*", "", name, flags=re.I)
    if not name:
        return "Loi (unnamed)"
    return f"Loi {name}"

results = {}
for pdf in pdfs:
    stem = pdf.stem  # e.g. "Law_MA_Loi_11.03"
    
    # Parse: Law_{country}_{name} OR Law_{name}
    m = re.match(r"^Law_([A-Za-z]{2,3})_(.+)$", stem)
    if m:
        country = m.group(1).upper()
        raw_name = m.group(2).replace("_", " ")
    else:
        m2 = re.match(r"^Law_(.+)$", stem)
        country = "MA"
        raw_name = m2.group(1).replace("_", " ") if m2 else stem.replace("_", " ")
    
    law_name = normalize_name(raw_name)
    
    print(f"\nIngesting {pdf.name}")
    print(f"  → law_name = {law_name!r}, country = {country!r}")
    try:
        added = ingest_pdf(str(pdf), law_name, country)
        results[law_name] = added
        print(f"  → {added} articles added")
    except Exception as e:
        print(f"  → FAILED: {type(e).__name__}: {e}")
        results[law_name] = f"ERROR: {e}"

# ============================================================
# STEP 5 — Before/after comparison
# ============================================================
conn = sqlite3.connect(str(DB))
after = dict(conn.execute("SELECT law_name, COUNT(*) FROM law_articles GROUP BY law_name").fetchall())
conn.close()

print("\n" + "=" * 80)
print("RESULTS (before → after)")
print("=" * 80)

all_laws = sorted(set(before.keys()) | set(after.keys()))
suspicious = []
for law in all_laws:
    b = before.get(law, 0)
    a = after.get(law, 0)
    if a > b and b > 0:
        status = f"🔴 INCREASED by {a-b}"
        suspicious.append(law)
    elif a < b:
        status = f"🟢 decreased by {b-a}"
    elif a == b:
        status = "🟡 unchanged"
    else:
        status = f"🆕 new"
    print(f"  {law!r:35s} {b:5d} → {a:5d}   {status}")

# ============================================================
# STEP 6 — Rollback guidance
# ============================================================
print("\n" + "=" * 80)
if suspicious:
    print(f"⚠️  SUSPICIOUS INCREASES: {suspicious}")
    print(f"   Rollback: Copy-Item '{backup}' 'backend/nogic.db' -Force")
else:
    print(f"✅ Counts look reasonable. Backup kept at: {backup}")
    print(f"   If satisfied: keep current nogic.db, delete backup manually later")
    print(f"   If not: Copy-Item '{backup}' 'backend/nogic.db' -Force")