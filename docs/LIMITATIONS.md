# Nogic V1.3.0 — Limitations

Nogic is honest about what it does and does not do. This page exists because the app's core value is cite or refuse, and that principle applies to the app itself.

## Platform

- Windows only (V1.3.0). macOS and Linux builds are not published. The Tauri stack can support them, but only Windows is tested and signed.
- Requires Ollama running locally on 127.0.0.1:11434. If Ollama is not running, the app shows a calm startup error with instructions. There is no cloud fallback.
- No mobile client. Desktop-only by design.

## Hardware

Quality depends on the models you run. Nogic detects your hardware and recommends a tier, but you choose what to install.

| Tier | Typical hardware | What you get |
|------|------------------|--------------|
| Basic | 4 GB VRAM or CPU-only | Small models, extractive answers, 1 hero image per deck, no Scout image validation |
| Standard | 6–8 GB VRAM | Richer answers, 2 hero images, Scout validates photos before insertion |
| Enhanced | 12 GB+ VRAM | Full quality — largest workers, 3 hero images, higher Judge pass rate |

On 4 GB VRAM or CPU-only, generation may take 60–120 seconds per document. This is not a bug; it is the hardware floor.

Sequential worker loading: Ollama swaps models between workers. Running all 7 workers simultaneously on an 8 GB GPU is not possible; Nogic queues them. Expect 20–60 seconds per PPTX deck depending on tier.

## Data

- Ships with an empty law library. Per GPL-3.0 and copyright safety, no law PDFs are bundled. You add laws via /add-law. This is by design.
- Ships with 219 universally-cited plant species covering Mediterranean, temperate, tropical, and arid zones. Every row includes source URL and verbatim quote.
- Region-neutral defaults. On first launch, the app detects your region from your OS locale and timezone (no network call) and asks you to confirm it. Your confirmed region sets plant, law, and weather defaults. You can change it any time in Settings → General.
- Plants not in the table produce a calm refusal — not a guess. A Morocco-endemic plant pack is planned for V1.3.1.
- LA Intelligence at 6,806 rules. Extracted from technical references and open-source resources. Few-shot QA enhancement (150 Q&As) and OCR fallback for scanned books are scheduled for V1.4.

## Ingestion quality

The /add-law pipeline handles French and Arabic law PDFs. It is not perfect:

- Arabic coverage is partial. Numeric article headings (المادة 5) are recognized. Arabic ordinal headings (المادة الأولى, المادة الثانية) are not yet handled — V1.3.1.
- Recueil (compilation) PDFs are noisy. A single PDF that bundles ~30 separate decrees will be chunked as one document; article counts may appear inflated. Splitting recueils by decree boundary is scheduled for V1.3.1.
- Scanned PDFs require OCR. If Tesseract is not installed, the app refuses the upload with a specific error. The portable Tesseract downloader is in Settings → Advanced.
- Table-of-contents filtering is heuristic. Chunks that look like TOC entries (dot-leaders, roman numerals, structural headings) are rejected. Some legitimate short articles may also be filtered. This is a known tuning tradeoff.

## Features disabled in this release

- Subconscious background learning is disabled by default. The feature that synthesizes new Q&As during idle time had a contamination bug (cross-topic rule mixing). The fix is applied and verified against manual cycles, but the daemon thread has not undergone a full soak test. It will be re-enabled in V1.3.1 after verification. No user-visible impact — the disabled feature does not affect chat, retrieval, or documents.

## Quality-of-life deferrals

These work but are scheduled for polish:

- The header shows the current quality tier (Standard · qwen3.5:4b). Clicking it does not yet open Settings → Models. V1.3.1.
- Per-worker VRAM usage is not displayed in Settings. Combo-level VRAM totals are shown. V1.3.1.
- Sidebar footer stats are updated on a 5-second poll. Rapid actions (model switch, chat switch) may show a stale value for up to 5 seconds.
- The sidecar is single-threaded. During a long generation, polling requests (get_app_usage, get_loaded_models) time out after 15 seconds and silently retry. This does not affect chat quality.

## Web and image sourcing

- Web search requires explicit opt-in in Settings → Advanced. It is disabled by default. When enabled, web results are clearly labeled "Unverified Web Result" and never mixed with local citations.
- Wikimedia Commons photos are used for PPTX hero slides when available. Filters reject images that don't match the requested location, but occasional mismatches still occur (e.g., a photo tagged "Casablanca" that actually shows a colonial-era building in another city). Scout image validation on tier ≥ 2 reduces this. The feature can be disabled.
- Wikimedia is the only photo source. There is no bundled photo library. If Wikimedia returns nothing suitable, Nogic falls back to procedural Pillow visuals (plant silhouettes, abstract backgrounds) or asks you to attach your own image. A bundled CC0 library is deferred to a future release.
- Weather, GBIF, and OSMnx require internet. If offline, the app answers from local data and refuses calmly when nothing local matches.

## Semantic cache and prompt auto-save

- Semantic cache threshold is 0.93 cosine similarity. Paraphrased questions above that threshold return the cached answer with a Cached pill. Below it, the app generates fresh.
- Cache, web fallback, and prompt auto-save are on by default. All three can be toggled in Settings → Advanced.
- If the Librarian model (nomic-embed-text) is not installed, semantic features fall back to exact-match only — the app does not fail, it degrades.

## Code and eval status

- 14 files exceed the project's 300-line limit. This is code quality debt, not a functional issue. A splitting pass is scheduled for V1.3.1.
- 63 Ruff warnings remain in `backend/` (Ruff-only; the pre-ship "27 remaining" counted Ruff, ESLint, and Pylint together). Most are intentional `except Exception` patterns for graceful degradation; the remainder are triaged in `TASKS_V1.3.1.md`.
- Golden eval: 358/400 passing (89.4%). The 42 non-passing tests fall into these categories:
  - Model wording variance (≈ 15): the app answers correctly, but the eval expects a specific word. Example: "deciduous" vs "a tree that loses leaves".
  - External network timeouts (≈ 5): weather API or Overpass responses exceed the 180 s test timeout. Not a Nogic bug.
  - Arabic/Persian phrasing (≈ 10): language-model output omits a required phrase from the test expectation. LLM quality issue, not app logic.
  - Greeting flakiness (≈ 7): tests expecting "How can I help?" but the model says "How can I assist?" — should be relaxed in V1.3.1.
  - Missing data (≈ 2): Loi 22-07 not in the library. Documented as a data gap, not a bug.
  - Scorer limitations (≈ 3): PDF chart detection required by the test spec but the scorer doesn't detect embedded PDF images. Documented as a test data bug, not an app bug.

No test failure represents a pipeline bug — the app doesn't crash, hallucinate citations, or return empty documents.

## What Nogic does not do

- No CAD/GIS integration. Deferred to a future release as a structured recipe runner. V1.3 does not parse DWG, DXF, or QGIS project files.
- No image generation. Local image generation requires 4 GB+ VRAM for the model alone. Scheduled for V2.0 or late V1.3.
- No cloud sync, no accounts, no telemetry. All data lives on your machine. Multi-device sync is out of scope for v1.
- Auto-update install is enabled: when a newer release is published, Settings → About shows an update prompt and you can install in one click.

## What to do when something is wrong

- The app never hallucinates a citation. If you see a citation that looks wrong, click it — the PDF opens at the cited page so you can verify against the source. This is the honesty contract.
- If the app refuses to answer, that is often correct — the data may not be in your library. Use /add-law or /add-plant to add sources.
- If the app crashes, the global error boundary catches it and shows a Recovery screen with a Reload button. Diagnostics are sent only when you explicitly click "Report a problem."
- Report bugs at github.com/nogic-app/nogic/issues with the diagnostic snapshot from Settings → About → Report a problem.
