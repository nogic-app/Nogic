"""Diagnose whether law article counts reflect real articles or page chunks."""
import sqlite3
import re
from pathlib import Path

DB = Path("backend/nogic.db")
if not DB.exists():
    print(f"ERROR: {DB} not found")
    raise SystemExit(1)

conn = sqlite3.connect(str(DB))
conn.row_factory = sqlite3.Row

# Group by law + country, count articles, show sample labels
print("=" * 80)
print("LAW ARTICLE DIAGNOSTIC")
print("=" * 80)

rows = conn.execute("""
    SELECT law_name, country, COUNT(*) as count
    FROM law_articles
    GROUP BY law_name, country
    ORDER BY law_name
""").fetchall()

for row in rows:
    law = row["law_name"]
    country = row["country"]
    count = row["count"]

    # Sample first 3 and last 3 articles by rowid
    samples = conn.execute(
        """
        SELECT article, page, substr(content, 1, 80) as preview
        FROM law_articles
        WHERE law_name = ? AND country = ?
        ORDER BY rowid
        """,
        (law, country),
    ).fetchall()

    print(f"\n{'='*80}")
    print(f"LAW: {law!r}  |  Country: {country}  |  Articles: {count}")
    print(f"{'='*80}")

    if samples:
        print(f"  First 3:")
        for s in samples[:3]:
            label = s["article"] or "(empty)"
            page = s["page"]
            preview = (s["preview"] or "").replace("\n", " ").strip()
            print(f"    [{label}] p.{page} — {preview}")

        print(f"  Last 3:")
        for s in samples[-3:]:
            label = s["article"] or "(empty)"
            page = s["page"]
            preview = (s["preview"] or "").replace("\n", " ").strip()
            print(f"    [{label}] p.{page} — {preview}")

        # Check if article labels look like real article numbers
        labels = [s["article"] for s in samples if s["article"]]
        if labels:
            # Are they numeric or contain "Article"/"Art"/"ART"?
            numeric_labels = sum(1 for l in labels if re.match(r"^\d+$", str(l).strip()))
            article_word_labels = sum(
                1 for l in labels
                if re.search(r"(?i)^(article|art\.?)\s*\d+", str(l))
            )

            # Check for sequential sequence (indicates real articles)
            numeric_vals = []
            for l in labels:
                m = re.search(r"(\d+)", str(l))
                if m:
                    numeric_vals.append(int(m.group(1)))

            sequential = all(
                numeric_vals[i + 1] - numeric_vals[i] == 1
                for i in range(len(numeric_vals) - 1)
            ) if len(numeric_vals) > 1 else False

            print(f"\n  Analysis:")
            print(f"    Pure numeric labels:  {numeric_labels}/{len(labels)}")
            print(f"    'Article N' labels:   {article_word_labels}/{len(labels)}")
            print(f"    Sequential sequence:  {sequential}")

            if numeric_labels + article_word_labels < len(labels) * 0.5:
                print(f"    🔴 LIKELY PAGE-CHUNKED — labels are not article numbers")
            elif sequential:
                print(f"    ✅ LIKELY REAL ARTICLES — labels are sequential")
            else:
                print(f"    🟡 UNCERTAIN — labels look like articles but not sequential")
        else:
            print(f"\n  🔴 NO ARTICLE LABELS — articles may be page chunks with null labels")

conn.close()
print("\n" + "=" * 80)
print("Diagnostic complete.")