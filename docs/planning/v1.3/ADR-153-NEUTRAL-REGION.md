# [ADR-153] Neutral Region Defaults

- **Date:** 2026-12-06
- **Status:** Accepted (supersedes PROJECT.md's "Morocco-first in data" clause)
- **Supersedes:** the "Global in ambition, Morocco-first in data" paragraph in PROJECT.md
- **Related:** ADR-082 (RAG for every non-web query), ADR-125 (Open-Meteo), ADR-126 (GBIF + OSMnx), ADR-127 (invisible intelligence), ADR-128 (default location), ADR-129 (weather follow-ups)

## Context

V1.x shipped with Morocco-first defaults because the founder and first testers were in Morocco and validated against Moroccan documents. This was correct for testing but not for the official V1.3.0 release:

1. A practitioner in the UK, France, or the Gulf opens the app and every plant search returns Moroccan species; every weather default points at Rabat; every law refusal says "not in the table" without explaining why.
2. The app claims "cite or refuse" as its core value. Silently defaulting to Morocco is a form of "cite" that is not transparent — the user did not ask for Morocco and cannot see that the app has chosen it.
3. The architecture already treats regions as data (PROJECT.md), and GBIF / OSMnx / Open-Meteo are globally capable. The Morocco hardcodes are vestigial, not structural.

V1.3.0 is the non-beta release. A user in any country should be able to install Nogic, understand what region it is working in, and either accept the default or change it — without reading source code.

## Decision

### 1. Region is detected from the OS, then confirmed

- On first launch (or first region-dependent action), the app derives a candidate region from **OS locale** (`locale.getdefaultlocale()`) and **IANA timezone** (`tzlocal.get_localzone()`).
- The candidate is shown to the user on a confirmation page: "We detected **Morocco** — is Rabat your working region? [Yes] [Change]". Rationale line: "This helps Nogic default to the right plants, laws, and weather. You can change it any time in Settings."
- **No network call** for detection. **No IP geolocation.** VPN users, corporate proxies, and travelers are not silently misrouted.
- If the OS locale is ambiguous (`en-US` under a UK keyboard is common), the app defaults to a neutral "no region selected" state and asks the user to pick from a country list.
- Persisted in SQLite as `default_region` (ISO 3166-1 alpha-2) and `default_city` (name string). Both changeable any time from Settings → General.

### 2. Law libraries ship empty in every region

- **No legal documents of any country are bundled with the app.** Copyright varies wildly; even public-domain statutes (Morocco, US federal) are not ours to redistribute under GPL-3.0 without careful review.
- The `/add-law` workflow is the only path to populate the library. Region selection changes the **upload tips** shown in the UI (e.g. "For Morocco, Loi 12.90 is available from the Bulletin Officiel"; "For the UK, legislation.gov.uk publishes consolidated statutes").
- The existing "foreign jurisdiction" refusal remains: queries about a country whose law is not loaded return a calm refusal naming the loaded region, not a web search.

### 3. Plants: 219 universally-cited species, Nogic-owned database

- The app ships with **219 verified plant species** covering Mediterranean, temperate, tropical, and arid zones.
- Target was 300; automated scraping yielded 219 with full provenance. The remainder will be added in V1.3.1.
- **The database is Nogic-owned JSON.** No source database is downloaded or bundled. Each row cites a publicly accessible horticultural page and quotes 1–2 verbatim sentences per field, which is fair-use citation rather than bulk reproduction.
- **Source priority per field**, in order: NC State Extension Plant Toolbox, RHS, Missouri Botanical Garden Plant Finder, Kew POWO. PFAF is a fallback citation only when the four primary sources are sparse. Never PFAF-first.
- **Per-field provenance.** Every row carries, for each of water_need, sun_exposure, mature_height, and common_name, a `{value, source_url, source_quote}` triple. A field either has all three or is explicitly `null` (rendered as "not on record" — never guessed).
- **`verified: true`** means all required fields are populated and carry per-field source URLs and verbatim quotes; records without adequate provenance are not counted among the 219.
- **The original 100 rows were audited** in N-C1, fixing known TODO/truncated quotes and wrong plant names.
- **200 new rows were drafted; 119 were hydrated with valid quotes.** The other 81 could not be automatically hydrated because of RHS/Kew bot protection and are deferred to V1.3.1.
- Plant queries for species not in the 219 produce a calm refusal with an `/add-plant` hint. GBIF fallback remains available.
- A separate Morocco-endemic plant pack (Argania spinosa, endemics not already in the 219) is deferred to V1.3.1 unless timeline allows.

### 4. Weather, site, and GBIF lose their Morocco hardcodes

- `default_region` and `default_city` replace every hardcoded `Rabat`, `MA`, `Morocco`, `Maroc`, `Casablanca` in weather, site analysis, and GBIF queries.
- If `default_region` is unset, the first weather/site query prompts for confirmation (same page as onboarding).
- GBIF occurrence filters use the confirmed region if set; if not set, they run globally.
- OSMnx geocoding is address-based (no country hardcode); this is a verification pass, not a change.

### 5. System prompts become region-neutral

- Remove "Moroccan" from any system prompt that describes the assistant (e.g. "Moroccan landscape architecture expert" → "landscape architecture expert").
- Keep Morocco as a **test fixture** in `backend/test_*.py`. Tests may use Morocco; the app must not assume it.
- The LA corpus (6,806 rules) is already region-neutral and does not need rewriting.

### 6. Eval suite splits into universal + data-dependent

- Every one of the 400 golden cases is reclassified as:
  - **universal** — no specific law/plant/city needed (routing, refusals, greeting behavior, document generation, chart rendering, plant-card structure, calendar/weather-card behavior, general LA knowledge).
  - **data-dependent** — requires a specific document, plant row, or city to be loaded before the test runs.
- **Data-dependent tests ship with open-license fixture PDFs** under `evals/fixtures/` (public-domain Moroccan law, Légifrance open data, US federal law — public domain, UK legislation — OGL). The fixtures are part of the eval harness, not the app installer. A fresh clone can reproduce every data-dependent test.
- The runner gains `--pack universal` and `--pack data-dependent`. The default full run reports both numbers.
- **Ship gate:** the universal eval must pass at **≥ 75%**. Target: **≥ 85%**. Below 75% is a blocker — the release does not tag. Between 75% and 85% ships with the number documented. Above 85% meets target.
- Release notes and every doc that cites "89.4%" are updated to dual reporting. The universal number is the headline; the data-dependent number proves the pipeline works when a document is loaded.

### 7. Project philosophy files are published

- `PROJECT.md`, `DECISIONS.md`, `DESIGN.md` are committed to the public repository at tag `v1.3.0`.
- `STATE.md` and `TASKS_*.md` remain internal (session working memory, in-progress checklists).
- `recent-decisions.md` (a working extract of DECISIONS.md) is deleted; it is redundant once DECISIONS.md is published.
- This closes the current gap where the app's "honesty contract" and 145+ ADRs are invisible to anyone outside the founder's disk.

## Consequences

**Positive**
- The app is usable by a landscape architect in any country on first launch.
- The honesty claim is preserved and strengthened.
- Eval results become auditable from a fresh clone.
- The 219 shipped plants have full per-field provenance.

**Negative**
- The universal eval score will be **lower** than 89.4% because that number counted data-dependent cases that only passed with Morocco loaded. Expected universal range: 75–85%. Release notes must show both.
- Existing users who already set Morocco retain it (region is persisted; only new installs prompt).
- The remaining 81 plants require provenance verification in V1.3.1.
- A `morocco-plant-pack.zip` release asset is deferred to V1.3.1.

**Neutral**
- Law library behavior is unchanged for existing users (already empty).
- Weather/site continue to work offline.

## Alternatives considered

**A. Ship V1.3.0 Morocco-first, neutralize in V1.4.** Rejected: V1.3.0 is the non-beta release.
**B. IP geolocation as the default.** Rejected: violates local-first; wrong for VPN users.
**C. Ship empty plant library, refuse all plant queries.** Rejected: zero-value first-run.
**D. Fork PROJECT.md and DECISIONS.md into public and private versions.** Rejected: divergence risk; code cites ADR numbers throughout.
**E. Keep all project files private.** Rejected: GPL-3.0 release should publish philosophy and decision history.

## References

- PROJECT.md non-negotiables #1 (local-first), #3 (provenance per field), #4 (nothing autonomous), #6 (no telemetry)
- ADR-082 (RAG for every non-web query)
- ADR-125, ADR-126, ADR-127, ADR-128, ADR-129
- TASKS_V1.3.md "V1.3.0 Neutralization Sprint"
