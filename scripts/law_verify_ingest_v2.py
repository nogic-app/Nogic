"""Verify law ingestion fix. Run from project root. Use --commit to apply."""
import sys
import os
import sqlite3
import shutil
import re
import inspect
from pathlib import Path

# CRITICAL: add backend to path so law_ingest imports work
PROJECT_ROOT = Path(__file__).parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)  # so relative paths in law_ingest work

commit = "--commit" in sys.argv

DB = Path("nogic.db")
LAWS_DIR = Path("data/laws")

# ============================================================
# STEP 1 — Current state
# ============================================================
print("=" * 80)
print("CURRENT STATE")
print("=" * 80)

if not DB.exists():
    print(f"[FAIL] {DB} not found")
    sys.exit(1)

pdfs = sorted(LAWS_DIR.glob("*.pdf"))
print(f"\nPDFs in {LAWS_DIR}/:")
for p in pdfs:
    size_mb = p.stat().st_size / 1024 / 1024
    print(f"  {p.name} ({size_mb:.2f} MB)")

conn = sqlite3.connect(str(DB))
print(f"\nCurrent law_articles counts:")
current = dict(conn.execute("SELECT law_name, COUNT(*) FROM law_articles GROUP BY law_name").fetchall())
for law, n in sorted(current.items()):
    print(f"  {law!r:35s} {n}")
conn.close()

# ============================================================
# STEP 2 — Verify ingest_pdf signature
# ============================================================
try:
    from law_ingest import ingest_pdf
    print(f"\n✅ ingest_pdf signature: {inspect.signature(ingest_pdf)}")
except ImportError as e:
    print(f"\n❌ Cannot import ingest_pdf: {e}")
    print(f"   sys.path[0] = {sys.path[0]}")
    print(f"   backend dir contents: {[f.name for f in BACKEND_DIR.glob('law_*.py')]}")
    sys.exit(1)

# ============================================================
# STEP 3 — Parse law name from filename
# ============================================================
def parse_filename(pdf_path: Path) -> tuple[str, str]:
    """Return (law_name, country). Normalize Loi prefix."""
    stem = pdf_path.stem  # e.g. Law_MA_12.90-fr
    m = re.match(r"^Law_([A-Za-z]{2,3})_(.+)$", stem)
    if m:
        country = m.group(1).upper()
        raw = m.group(2)
    else:
        country = "MA"
        raw = stem.replace("Law_", "", 1)
    
    # Normalize name: collapse Loi prefix, keep language suffix (-fr, -ar) if present
    raw = raw.replace("_", " ")
    # If already starts with "Loi", just strip and re-add once
    raw = re.sub(r"^\s*loi\s*", "", raw, flags=re.I).strip()
    
    # Preserve language variant (fr/ar/AR/ar) as part of name
    lang_suffix = ""
    lang_match = re.search(r"[-_](fr|ar|en)$", raw, re.I)
    if lang_match:
        lang_suffix = f"-{lang_match.group(1).upper()}"
        raw = raw[: lang_match.start()]
    
    return f"Loi {raw}{lang_suffix}".strip(), country

print("\nFilename → law_name mapping:")
for p in pdfs:
    name, country = parse_filename(p)
    print(f"  {p.name:40s} → {name!r} ({country})")

# ============================================================
# STEP 4 — Dry run
# ============================================================
if not commit:
    print("\n" + "=" * 80)
    print("DRY RUN — no changes made")
    print("=" * 80)
    print("\nTo apply: python scripts/law_verify_ingest_v2.py --commit")
    sys.exit(0)

# ============================================================
# STEP 5 — Backup + re-ingest
# ============================================================
print("\n" + "=" * 80)
print("APPLYING RE-INGEST")
print("=" * 80)

backup = DB.with_name("nogic.db.before-ingest-test")
if not backup.exists():
    shutil.copy2(DB, backup)
    print(f"Backed up DB to: {backup}")
else:
    print(f"Backup already exists at: {backup}")

conn = sqlite3.connect(str(DB))
before = dict(conn.execute("SELECT law_name, COUNT(*) FROM law_articles GROUP BY law_name").fetchall())
total_before = sum(before.values())
conn.execute("DELETE FROM law_articles")
conn.execute("DELETE FROM law_article_hashes")
conn.commit()
conn.close()
print(f"Cleared {total_before} article rows")

results = {}
for pdf in pdfs:
    law_name, country = parse_filename(pdf)
    print(f"\nIngesting {pdf.name}")
    print(f"  → law_name = {law_name!r}, country = {country!r}")
    try:
        added = ingest_pdf(str(pdf), law_name, country)
        results[law_name] = added
        print(f"  → {added} articles")
    except Exception as e:
        print(f"  → FAILED: {type(e).__name__}: {e}")
        results[law_name] = f"ERROR: {e}"

# ============================================================
# STEP 6 — Compare
# ============================================================
conn = sqlite3.connect(str(DB))
after = dict(conn.execute("SELECT law_name, COUNT(*) FROM law_articles GROUP BY law_name").fetchall())
conn.close()

print("\n" + "=" * 80)
print("RESULTS")
print("=" * 80)

suspicious = []
for law in sorted(set(before.keys()) | set(after.keys())):
    b = before.get(law, 0)
    a = after.get(law, 0)
    if a > b and b > 0:
        status = f"🔴 INCREASED +{a-b}"
        suspicious.append(law)
    elif a < b:
        status = f"🟢 -{b-a}"
    elif a == b:
        status = "🟡 same"
    else:
        status = "🆕 new"
    print(f"  {law!r:35s} {b:5d} → {a:5d}   {status}")

print("\n" + "=" * 80)
if suspicious:
    print(f"⚠️  INCREASES: {suspicious}")
    print(f"   Rollback: Copy-Item 'nogic.db.before-ingest-test' 'nogic.db' -Force")
else:
    print(f"✅ Counts look reasonable")
    print(f"   Keep: current nogic.db")
    print(f"   Delete backup when satisfied: Remove-Item 'nogic.db.before-ingest-test'")