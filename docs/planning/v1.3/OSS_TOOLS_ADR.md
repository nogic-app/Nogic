# ADR-125 — Open-Source Tool Deployment (Workstream 5)

- **Date:** Nov 12, 2026
- **Status:** Accepted (recommendation implemented as a proof of concept)
- **Supersedes:** nothing; extends the Workstream 5 row in `TASKS_V1.3.md`.

## Context

Nogic is local-first: every network call must be explicit, opt-in, and
attributed (PROJECT.md non-negotiable #1). The app is GPL-3.0, so any code we
link against must be GPL-compatible, and any data we redistribute or quote
must carry its licence and attribution.

Workstream 5 asks for open-source APIs, datasets, and Python libraries that
extend Nogic's capabilities for landscape architects **without** breaking
those rules. This record ranks the candidates and names the one to integrate
first.

### Constraints applied to every candidate

1. **Licence compatible with GPL-3.0** — permissive (MIT/BSD/Apache/CC0/CC
   BY), weak copyleft, or service-side AGPL is fine. Copyleft *data*
   (CC BY-SA) is acceptable only if we never redistribute derived data.
2. **Free tier without a credit card or API key** — Nogic has no billing
   backend and cannot manage secrets.
3. **Local-first compatible** — either the data can be cached/bundled
   locally, or the call is clearly gated behind an explicit opt-in.
4. **Cite-or-refuse compatible** — responses must be attributable to a named
   source with a URL, never blended silently into model output.
5. **Real value for a landscape architect** — site analysis, planting,
   microclimate, soil, access, or code/standards research.

## Candidates considered

| # | Tool | Licence (code / data) | Integration cost | Local-first fit |
|---|------|----------------------|------------------|-----------------|
| 1 | **Open-Meteo** (forecast, archive, air quality, elevation) | Server AGPL-3.0 / **data CC BY 4.0** | Very low — plain HTTPS GET, no SDK, no API key | Opt-in HTTP; self-hostable server for air-gapped use |
| 2 | **GBIF** (species occurrences) | Client libs Apache-2.0 / **data CC0, CC BY or CC BY-NC per record** | Low — REST + JSON, no key | Opt-in HTTP; results cacheable locally |
| 3 | **OSMnx** (street networks, POIs, orientation) | **MIT** (code) / OSM data **ODbL** (attribution) | Medium — pip install, pulls networkx/pandas/shapely, hits Overpass | Opt-in HTTP; heavier dependency tree |
| 4 | **Wikidata / DBpedia** (structured general knowledge) | **CC0** (Wikidata) / CC BY-SA (DBpedia) | Low — SPARQL/REST, no key | Opt-in HTTP; low domain value for cited standards |
| 5 | **SoilGrids** (ISRIC 250 m soil properties) | **CC BY 4.0** data, GPL-3.0 code | Medium — REST API currently **paused**; WCS/tile bulk access instead | Opt-in HTTP; bulk rasters are large |
| 6 | **Natural Earth** (vectors: coastlines, roads, landuse) | **Public domain** | High — bulk download + local raster/vector handling | Best of all: fully offline once bundled |
| 7 | **iNaturalist / eBird** (observation records) | CC0–CC BY per record | Medium — paginated REST, rate limits, attribution per record | Opt-in HTTP |

## Detailed notes on the ranked three

### 1. Open-Meteo — *recommended first*

- **Name:** Open-Meteo Forecast / Archive / Air Quality / Elevation APIs.
- **License:** Server code AGPL-3.0 (we do **not** link it — we call it over
  HTTP, so no copyleft obligation attaches to Nogic). **All API data is CC BY
  4.0** and must be attributed.
- **Cost:** Free for non-commercial use: no key, no sign-up, ≤ 10,000 calls/day,
  5,000/hour, 600/minute. Commercial use requires a paid plan. Nogic is
  non-commercial, so the free tier applies.
- **How it helps a landscape architect:**
  - **Site analysis memo:** current conditions and a 3-day forecast for the
    parcel under study — rain, wind, temperature swing, humidity.
  - **Planting design:** frost risk, hot-day counts, and rainfall totals feed
    directly into species selection and irrigation sizing for the Moroccan
    plant table.
  - **Microclimate evidence:** a citable, timestamped data point for a report
    instead of "it is usually hot in Rabat".
  - **Air-quality and elevation endpoints** later cover dust/NO₂ exposure and
    slope-related drainage questions with the same request pattern.
- **Risks:** free tier is non-commercial only (Nogic is non-commercial, and
  commercial users must buy a plan); attribution is mandatory; offline mode
  must degrade to a calm notice rather than an invented forecast.

### 2. GBIF — Global Biodiversity Information Facility

- **Name:** GBIF species and occurrence APIs (`api.gbif.org`).
- **License:** API client code Apache-2.0; **occurrence records are CC0, CC BY
  or CC BY-NC depending on the publisher**, and each record carries its own
  licence, so we must display the licence and dataset DOI per result.
- **Cost:** Free, no key, polite-use rate limits (~3 requests/second).
- **How it helps a landscape architect:**
  - Evidence that a species genuinely occurs at a given latitude/longitude —
    a "does it actually grow here?" check that the 20-row verified plant
    table cannot answer for a new region.
  - Native-species shortlists for a site, with occurrence dates and
    coordinate uncertainty, citable in a planting plan.
  - Directly supports the "regions are data, not code" promise: a Morocco
    plant table can be *extended* by GBIF rather than rewritten.
- **Risks:** record-level licences vary (CC BY-NC records are unusable in a
  commercial context); occurrence data is evidence of a sighting, not a
  horticultural guarantee — it must never be presented as verified plant
  provenance, only as an external observation with its own source.

### 3. OSMnx — OpenStreetMap network analysis

- **Name:** `osmnx` Python package.
- **License:** **MIT** (code); OpenStreetMap data is **ODbL** and requires
  attribution — OSMnx prints the attribution and we would surface it.
- **Cost:** Free. `pip install osmnx` (Python ≥ 3.11) pulls networkx, pandas,
  geopandas/shapely, requests; the data calls hit the Overpass API.
- **How it helps a landscape architect:**
  - Street-network centrality, block structure, and walking/driving
    accessibility for a site — the quantitative half of a site analysis.
  - Building footprints, POIs, transit stops, and street orientation diagrams
    for the same map card `/site` already renders.
  - Replaces hand-waved "good access" claims with graph metrics.
- **Risks:** the heaviest dependency of the set (geospatial stack inflates the
  PyInstaller bundle and build time); Overpass is a shared public endpoint
  with its own usage policy; it does not run offline.

### Not ranked: Wikidata / DBpedia

Both are licence-clean (Wikidata is CC0) and cheap to query, but they do not
solve a Nogic problem. Nogic may not cite or reproduce copyrighted standards
(ISO/DIN/NF/EN/Neufert — Workstream 2), and Wikidata has no curated corpus of
landscape norms; what it does offer (units, ontology, generic facts) the local
model already handles. Adding an unverifiable knowledge graph next to the
"cite or refuse" pipeline creates more provenance work than value. Revisit
only if a specific structured field (e.g. country-level building-code
identifiers) needs a canonical ID.

### Not ranked: SoilGrids and Natural Earth

- **SoilGrids** is the most useful *dataset* on this list for planting design
  (pH, clay/sand/silt, organic carbon, CEC at 250 m), but ISRIC has
  **paused the REST API** with no restoration timeline and caps fair use at
  5 calls/minute; bulk access means shipping large rasters. Ranked as the
  next dataset to revisit once the API returns.
- **Natural Earth** is public domain and perfectly offline, but it is
  cartographic base data the app already gets from OpenStreetMap tiles.

## Ranking (by utility × licence safety × integration effort)

1. **Open-Meteo** — highest day-to-day value for site and planting work,
   zero setup, no key, CC BY 4.0 attribution already fits Nogic's source
   footer pattern, and it degrades cleanly to a calm refusal offline.
2. **GBIF** — strongest long-term value for the plant table, but needs a
   per-record licence display and an "observation, not provenance" rule
   before it can be shown next to verified rows.
3. **OSMnx** — real analytical power, but the geospatial dependency cost and
   Overpass dependency make it third despite the MIT licence.

## Decision

Integrate **Open-Meteo first**, as a proof of concept:

1. New sidecar action **`fetch_weather(lat, lon)`** in `backend/main.py`,
   backed by `backend/weather_api.py`.
2. Two explicit triggers only: the **`/weather "<location>"`** slash command,
   and a natural-language weather question that matches a strict ask pattern
   ("What is the weather in Rabat?", "Rabat weather"). Ordinary chat is never
   hijacked.
3. **Opt-in setting `enable_external_apis`** (SQLite, default `false`,
   Settings → Advanced → External APIs). When it is off, no request leaves the
   machine and the app answers with a calm notice explaining how to turn it
   on.
4. Every answer carries the CC BY 4.0 attribution line and is excluded from
   the semantic cache so a stale forecast is never replayed as a live one.

## Consequences

- One new SQLite setting (additive migration, default off) and one new
  frontend toggle mirrored through `settingsSchema.ts`, `settingsStorage.ts`,
  and `SettingsContext.tsx`.
- `docs/DOCUMENTATION.md` gains the `/weather` command and an updated network
  call list.
- GBIF and OSMnx remain unimplemented; the "integrate the top 3" roadmap item
  stays open with 1 of 3 done.
- The free Open-Meteo tier is non-commercial: a future commercial Nogic build
  must either buy a plan or self-host the AGPL server.
