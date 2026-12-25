"""Categorize TASKS_V1.3.md items across version files. Idempotent, safe to re-run."""
from pathlib import Path

V13 = Path("TASKS_V1.3.md")
V131 = Path("TASKS_V1.3.1.md")
V14 = Path("TASKS_V1.4.md")
V20 = Path("TASKS_V2.0.md")

content = V13.read_text(encoding="utf-8")

# ============================================================
# 1. MARK 8 DONE ITEMS AS [x]
# ============================================================
DONE_ITEMS = [
    "Wire up real-time hardware stats to the Sidebar footer progress bars.",
    "Create 300 Golden Q&As for the eval suite.",
    "Write 100 Golden Q&As for Law.",
    "Write 100 Golden Q&As for Plants.",
    "Write 100 Golden Q&As for Landscape Architecture rules.",
    "Update existing en/fr/ar/es/pt translations for V1.3.",
    "Phase 2 UI fixes: make the collapsed avatar open Settings, show the Nogic glyph above New Chat, and move Stop to the send-button position; verify natively.",
    "Update `.vscode/settings.json` to exclude heavy folders (fix 3GB RAM issue).",
]

print("=" * 70)
print("MARKING DONE ITEMS")
print("=" * 70)
for item in DONE_ITEMS:
    old = f"- [ ] {item}"
    new = f"- [x] {item}"
    if old in content:
        content = content.replace(old, new, 1)
        print(f"  ✅ {item[:65]}")
    else:
        print(f"  ⚠️  Not found: {item[:65]}")

# ============================================================
# 2. EXTRACT ITEMS TO MOVE (remove from V1.3)
# ============================================================
V131_ITEMS = [
    "Investigate the sidecar serial stdin loop stalling ~10-30s under load (\"The sidecar did not answer ...\" timeouts that self-recover) and the `invalid get_app_usage`/`get_loaded_models` warnings while Ollama is offline.",
    "Retranslate onboarding.step5Body and step5Hint in all 17 non-English locales.",
    "Optimize SQLite queries for the new worker routing.",
    "Implement automated UI showcase recording (using Playwright/WebDriver for Tauri).",
    "Deferred (E2): bundle a local plant-photo library for fully offline decks.",
]

V14_ITEMS = [
    "Write ADR for Copyright-Safe Corpus Derivation (summary-only, license-tagged).",
    "Implement OCR fallback for scanned books.",
    "Implement chapter/page splitting and summarization pipeline.",
    "Create the derived \"Nogic-LA\" SQLite database schema (rules, dimensions, standards).",
    "Populate Nogic-LA DB with summaries from technical books.",
    "Gather 20+ open-source landscape architecture resources (e.g., IntechOpen).",
    "Extract and summarize the open-source resources into the Nogic-LA DB.",
    "Create 150 Few-Shot Q&As (Perfect Match, Strict Refusal, Complex Reasoning, Diagram).",
    "Write 50 Perfect Match Few-Shot Q&As.",
    "Write 50 Strict Refusal Few-Shot Q&As.",
    "Write 30 Complex Reasoning Few-Shot Q&As.",
    "Write 20 Diagram Few-Shot Q&As.",
    "Expand Golden Q&As to 1000 cases.",
]

V20_ITEMS = [
    "Write ADR for removing hardcoded Moroccan/Arabic defaults.",
    "Remove `country=MA` hardcoded fallbacks in SQLite and FTS5.",
    "Remove hardcoded Moroccan plants/laws from default prompts.",
]

print("\n" + "=" * 70)
print("MOVING DEFERRALS OUT OF V1.3")
print("=" * 70)

def extract(items, target_label):
    """Remove items from V1.3 content, return list of items found."""
    found = []
    global content
    for item in items:
        old = f"- [ ] {item}"
        if old in content:
            content = content.replace(old + "\n", "", 1)
            found.append(item)
            print(f"  📦 {target_label}: {item[:60]}")
    return found

moved_v131 = extract(V131_ITEMS, "V1.3.1")
moved_v14 = extract(V14_ITEMS, "V1.4")
moved_v20 = extract(V20_ITEMS, "V2.0")

# ============================================================
# 3. SAVE UPDATED V1.3
# ============================================================
V13.write_text(content, encoding="utf-8")
print(f"\n✅ TASKS_V1.3.md saved ({len(moved_v131)} moved to V1.3.1, {len(moved_v14)} to V1.4, {len(moved_v20)} to V2.0)")

# ============================================================
# 4. UPDATE TASKS_V1.3.1.md (append new deferrals)
# ============================================================
if not V131.exists():
    V131.write_text("# Nogic v1.3.1 - Official Hotfixes\n", encoding="utf-8")
v131_content = V131.read_text(encoding="utf-8")

# New V1.3.1 items not already documented
NEW_V131 = {
    "## Ingestion quality": [
        "V1.3.1: Split recueil PDFs (Loi 22.80) by decree boundaries using sub_law field. Currently 1988 chunks from a ~30-law compilation.",
        "V1.3.1: Expand Arabic article detection to handle ordinal headings (المادة الأولى, المادة الثانية) for Loi 12.90-AR (31/88 articles currently).",
        "V1.3.1: Add content-hash dedup to /add-law flow to reject duplicate uploads with different filenames.",
    ],
    "## Eval suite quality": [
        "V1.3.1: Add law-presence preflight to eval suite (verify Loi 12.90, Loi 22.80 are in library before running RAG tests).",
    ],
    "## Performance": [
        "Investigate the sidecar serial stdin loop stalling ~10-30s under load (\"The sidecar did not answer ...\" timeouts that self-recover) and the `invalid get_app_usage`/`get_loaded_models` warnings while Ollama is offline.",
        "Optimize SQLite queries for the new worker routing.",
    ],
    "## UI polish": [
        "Retranslate onboarding.step5Body and step5Hint in all 17 non-English locales.",
        "Implement automated UI showcase recording (using Playwright/WebDriver for Tauri).",
    ],
    "## Content": [
        "Deferred (E2): bundle a local plant-photo library for fully offline decks.",
    ],
}

for section, items in NEW_V131.items():
    if section not in v131_content:
        v131_content += f"\n\n{section}\n"
    for item in items:
        line = f"- [ ] {item.removeprefix('V1.3.1: ')}"
        if line not in v131_content:
            v131_content += line + "\n"
            print(f"  ➕ V1.3.1: {item[:60]}")

V131.write_text(v131_content, encoding="utf-8")
print(f"✅ TASKS_V1.3.1.md updated")

# ============================================================
# 5. CREATE TASKS_V1.4.md
# ============================================================
if not V14.exists():
    v14_content = """# Nogic v1.4 - LA Intelligence & Corpus Enhancement

V1.3 ships with a functional LA corpus (6,806 rules + 196 static QAs + TF-IDF retrieval). V1.4 expands it substantially with expert-authored few-shot Q&As, additional corpus sources, and a comprehensive eval suite.

## Corpus derivation

- [ ] Write ADR for Copyright-Safe Corpus Derivation (summary-only, license-tagged).
- [ ] Implement OCR fallback for scanned books.
- [ ] Implement chapter/page splitting and summarization pipeline.
- [ ] Create the derived "Nogic-LA" SQLite database schema (rules, dimensions, standards).
- [ ] Populate Nogic-LA DB with summaries from technical books.
- [ ] Gather 20+ open-source landscape architecture resources (e.g., IntechOpen).
- [ ] Extract and summarize the open-source resources into the Nogic-LA DB.

## Few-shot Q&A corpus

- [ ] Create 150 Few-Shot Q&As (Perfect Match, Strict Refusal, Complex Reasoning, Diagram).
- [ ] Write 50 Perfect Match Few-Shot Q&As.
- [ ] Write 50 Strict Refusal Few-Shot Q&As.
- [ ] Write 30 Complex Reasoning Few-Shot Q&As.
- [ ] Write 20 Diagram Few-Shot Q&As.

## Eval expansion

- [ ] Expand Golden Q&As from 400 to 1000 cases.
"""
    V14.write_text(v14_content, encoding="utf-8")
    print(f"✅ TASKS_V1.4.md created ({len(v14_content.splitlines())} lines)")
else:
    print(f"ℹ️  TASKS_V1.4.md already exists — leaving untouched")

# ============================================================
# 6. UPDATE TASKS_V2.0.md (preserve existing content, prepend new)
# ============================================================
existing_v20 = V20.read_text(encoding="utf-8") if V20.exists() else ""

v20_header = """# Nogic v2.0 - Internationalization & Expansion

By design, V1.x ships with Morocco-first data (per PROJECT.md: "v1 ships with Moroccan law and Moroccan plant data because that's where the first users — and the founder's own testing — live"). V2.0 transitions to a neutral default with country selection on first launch.

## Morocco-first → global-first

- [ ] Write ADR for removing hardcoded Moroccan/Arabic defaults.
- [ ] Remove `country=MA` hardcoded fallbacks in SQLite and FTS5.
- [ ] Remove hardcoded Moroccan plants/laws from default prompts.
- [ ] Add country selector on first launch and in Settings → General.
- [ ] Ship with empty law library per region (user adds their own).
- [ ] Add region-appropriate plant defaults (or ship with zero plants).

## Future work (preserved from prior V2.0 notes)

"""

# Check if V2.0 was already modernized
if existing_v20.startswith("# Nogic v2.0 - International"):
    print(f"ℹ️  TASKS_V2.0.md already modernized — leaving untouched")
else:
    V20.write_text(v20_header + existing_v20, encoding="utf-8")
    print(f"✅ TASKS_V2.0.md updated (prepended new content, preserved {len(existing_v20)} chars)")

print("\n" + "=" * 70)
print("SUMMARY")
print("=" * 70)
print(f"DONE items marked:  {len(DONE_ITEMS)}")
print(f"To V1.3.1:          {len(moved_v131)} + {sum(len(v) for v in NEW_V131.values())} additional")
print(f"To V1.4:            {len(moved_v14)} (new file created)")
print(f"To V2.0:            {len(moved_v20)} (merged into existing file)")
print(f"\nRun: python scripts/check_evals.py  (verify eval files still parse)")
print(f"Run: Get-Content TASKS_V1.3.md | Select-String '- \\[ \\]'  (see remaining ship blockers)")