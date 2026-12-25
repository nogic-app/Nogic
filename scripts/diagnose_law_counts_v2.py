"""Corrected law article diagnostic using real schema (article_num, not article)."""
import sqlite3
import re

conn = sqlite3.connect("backend/nogic.db")
conn.row_factory = sqlite3.Row

print("=" * 80)
print("LAW ARTICLE DIAGNOSTIC v2")
print("=" * 80)

laws = conn.execute("""
    SELECT law_name, country, COUNT(*) as count
    FROM law_articles
    GROUP BY law_name, country
    ORDER BY law_name
""").fetchall()

EXPECTED_COUNTS = {
    "Loi 11.03": (80, 130),      # environment law, ~110 articles
    "Loi 12.03": (15, 35),        # EIA law, ~24 articles
    "Loi 22.80": (30, 60),        # heritage law, ~40 articles
    "Loi 25.90": (80, 150),       # subdivisions law, ~120 articles
    "Loi 36.15": (100, 250),      # water law, ~170 articles
    "Loi CCAG-T": (0, 0),         # not a law, skip count check
    "Loi 12.90": (70, 100),       # urbanism law, ~80-90 articles
}

for law_row in laws:
    law = law_row["law_name"]
    country = law_row["country"]
    count = law_row["count"]

    print(f"\n{'='*80}")
    print(f"LAW: {law!r} | {country} | {count} rows")
    print(f"{'='*80}")

    # Get sample article labels
    rows = conn.execute("""
        SELECT article_num, page_num, substr(content, 1, 80) as preview
        FROM law_articles
        WHERE law_name = ? AND country = ?
        ORDER BY rowid
    """, (law, country)).fetchall()

    if not rows:
        print("  (no rows)")
        continue

    # Sample article labels
    labels = [r["article_num"] for r in rows]

    # How many are pure numbers?
    numeric = sum(1 for l in labels if l and re.match(r"^\d+$", str(l).strip()))
    has_article_prefix = sum(1 for l in labels if l and re.search(r"(?i)(article|art\.?)\s*\d+", str(l)))
    empty_labels = sum(1 for l in labels if not l or not str(l).strip())
    non_numeric = count - numeric - has_article_prefix - empty_labels

    print(f"  Label analysis ({count} rows):")
    print(f"    Pure numeric:     {numeric}")
    print(f"    'Article N':      {has_article_prefix}")
    print(f"    Empty/null:       {empty_labels}")
    print(f"    Other:            {non_numeric}")

    # Check for duplicates
    dupes = conn.execute("""
        SELECT article_num, COUNT(*) as c
        FROM law_articles
        WHERE law_name = ? AND country = ?
        GROUP BY article_num
        HAVING COUNT(*) > 1
        ORDER BY c DESC
        LIMIT 5
    """, (law, country)).fetchall()

    if dupes:
        print(f"  DUPLICATE article_num values (top 5):")
        for d in dupes:
            print(f"    {d['article_num']!r} appears {d['c']} times")

    # Max article number
    max_article = conn.execute("""
        SELECT MAX(CAST(article_num AS INTEGER)) FROM law_articles
        WHERE law_name = ? AND country = ? AND article_num GLOB '[0-9]*'
    """, (law, country)).fetchone()[0]

    if max_article:
        print(f"  Max numeric article: {max_article}")

    # Verdict
    verdict = "UNCERTAIN"
    reasons = []

    if count > 500:
        verdict = "LIKELY PAGE-CHUNKED"
        reasons.append(f"count {count} is far too high for a real law")
    if dupes:
        verdict = "HAS DUPLICATES"
        reasons.append(f"{len(dupes)}+ duplicate article_num values")
    if empty_labels > count * 0.3:
        verdict = "MANY NULL LABELS"
        reasons.append(f"{empty_labels}/{count} articles have no label")

    # Check against expected range
    base_law = law.replace("Loi ", "").replace("Loi", "").strip()
    expected = None
    for key, rng in EXPECTED_COUNTS.items():
        if base_law.startswith(key.replace("Loi ", "")) or key.replace("Loi ", "") in base_law:
            expected = rng
            break

    if expected and expected[0] > 0:
        lo, hi = expected
        if count < lo:
            verdict = "COUNT TOO LOW"
            reasons.append(f"expected {lo}-{hi}, got {count} (possible ingestion failure)")
        elif count > hi:
            verdict = "COUNT TOO HIGH"
            reasons.append(f"expected {lo}-{hi}, got {count}")

    print(f"  VERDICT: {verdict}")
    if reasons:
        for r in reasons:
            print(f"    - {r}")

    # Show sample
    print(f"  Sample rows:")
    for r in rows[:3]:
        print(f"    [{r['article_num']!r:12}] p.{r['page_num']} — {r['preview']!r}")

conn.close()
print("\n" + "=" * 80)
print("Diagnostic complete.")