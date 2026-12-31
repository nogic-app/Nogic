<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/nogic-logo-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/nogic-logo-light.png">
  <img alt="Nogic" src="docs/assets/nogic-logo-light.png" width="240">
</picture>

**Cite or refuse.** A local-first AI colleague for landscape architecture.

![license GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)
![release](https://img.shields.io/github/v/release/nogic-app/Nogic?label=release)
![platform Windows](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-blue)
![requires Ollama](https://img.shields.io/badge/requires-Ollama%20(local)-orange)
![telemetry none](https://img.shields.io/badge/telemetry-none-brightgreen)
![languages](https://img.shields.io/badge/languages-18%20(RTL%20%2B%20LTR)-blue)

</div>

![Nogic workspace: the welcome screen with three prompt cards â€” ask about local law, native plants, or your site](docs/assets/hero.png)

Nogic is a desktop app that runs entirely on your machine: a Tauri shell, a Python sidecar over stdio JSON-RPC, SQLite for storage, and Ollama for the models. It answers questions about landscape law and plants from **sources you give it** â€” an indexed article with a clickable PDF page, a plant row with a source URL and a verbatim quote per field â€” and refuses calmly when the data is not there. No accounts, no cloud, no telemetry.

> **Official downloads only.** Releases live on the [Releases page](https://github.com/nogic-app/Nogic/releases/latest). The installer is not code-signed yet, so Windows SmartScreen warns the first time you run it: **More info â†’ Run anyway**. Auto-update manifests are signed; the app checks `releases/latest/download/latest.json`. Not us: `nogic.dev` and the "Nogic" VS Code extension are unrelated projects â€” this repository is the desktop app.

## Install

[![Download Nogic for Windows](https://img.shields.io/badge/â¬‡%20Download%20Nogic%20for%20Windows-V1.3.1-2ea44f?style=for-the-badge)](https://github.com/nogic-app/Nogic/releases/latest)

~235 MB Â· GPL-3.0 Â· Windows 10/11 x64

| | |
|---|---|
| OS | Windows 10 / 11 (x64). macOS and Linux are not published in V1.3.1. |
| Models | [Ollama](https://ollama.com) running on `127.0.0.1:11434`. There is no cloud fallback. |
| Installer | `Nogic_1.3.1_x64-setup.exe` â€” unsigned, see the SmartScreen note above |
| First launch | 7-step onboarding: name â†’ local models â†’ choose a model â†’ laws â†’ **region** â†’ smart features â†’ quality mode |
| Updates | Settings â†’ About checks GitHub; signed updates install in one click from V1.3.1 onward |

On first launch Nogic detects a candidate region from your OS locale and IANA timezone (no network call, no IP geolocation) and asks you to confirm it. The confirmed region sets plant, law, and weather defaults and can be changed any time in **Settings â†’ General**.

### Verify your download

Every release ships `SHA256SUMS` next to the installer. In PowerShell:

```powershell
(Get-FileHash .\Nogic_1.3.1_x64-setup.exe -Algorithm SHA256).Hash.ToLower()
Select-String -Path .\SHA256SUMS -Pattern Nogic_1.3.1_x64-setup.exe -SimpleMatch
```

The hash from the first command must equal the one on the line the second prints.

## The contract

| You ask about | You get | If the data is missing |
|---|---|---|
| Law | the quoted article + a clickable PDF page | a calm refusal â€” `/add-law` to add PDFs |
| A plant | a row from the verified table with a source URL and verbatim quote per field | a calm refusal â€” `/add-plant`; GBIF fallback |
| Weather / site | a live Open-Meteo card / OSMnx walkability analysis with attribution | a calm refusal offline |
| Anything else | a local model answer grounded in the LA corpus | refusal over invention |

Every citation opens the PDF at the cited page. A citation that looks wrong is one click away from the source. That is the whole idea.

## What's new in V1.3.1

- **Region-neutral defaults** â€” OS locale + timezone detection, confirmed once; law libraries ship empty in every region by design.
- **219 verified plants** with per-field provenance (up from 100).
- **Four document formats** â€” PPTX, PDF, Word, Excel â€” with charts, plant-card grids, mood boards, Wikimedia photos with attribution, and procedural art offline.
- **18 languages**, right-to-left Arabic and Persian, left-to-right Hindi and the rest.
- **Error hardening** â€” a missing model, an empty library or Ollama offline all resolve to a calm next step; the crash screen's Reload restores the last database backup.
- **Signed auto-update** from the GitHub release manifest.

Full notes: [docs/release-notes/V1.3.1.md](docs/release-notes/V1.3.1.md).

## Features

- **Honest law RAG.** FTS5 over the PDFs you upload. Answers quote the article, carry the PDF page, and pass a citation guard. Foreign jurisdictions are refused â€” never web-searched.
- **219 verified plants.** Every row carries a source URL and a verbatim quote per field; `verified` means the quote appears on the cited page. Unknown species refuse, then fall back to GBIF.
- **Seven-worker architecture.** Supervisor, Router, Librarian, Architect, Judge, Scout, Scribe â€” routed per task, with installed-model fallbacks. The live pipeline trace shows each worker's step while the answer streams.
- **Documents that hold up.** 20 template variants for PDF, Word and PPTX (Client Summary, Client Pitch, Site Analysis, Plant Palette, Maintenance Plan, Checklist, Legal Referenceâ€¦), auto-detected from the prompt; charts grounded in retrieved data; plant cards rendered locally.
- **Invisible intelligence.** Open-Meteo weather cards (CC BY 4.0), GBIF biodiversity (CC BY 4.0), OSMnx site analysis with a walkability score (ODbL) â€” no commands to remember.
- **Quality tiers that match the hardware.** Basic / Standard / Enhanced from detected VRAM and RAM; a Model Advisor for worker combos; the header shows tier and active model; Basic switches small models to extractive answers and says so.
- **Nothing autonomous.** Every write â€” files, plant table, law ingestion â€” sits behind an approval card.
- **No telemetry.** Logs rotate daily and stay local; diagnostics leave the device only when you click *Report a problem*.
- **Calm errors.** Structured errors with a recovery action; a missing active model shows a banner with an *Open Settings* button instead of an error page.
- **Semantic cache and prompt auto-save** are on by default; both toggle in Settings â†’ Advanced.

## How it works

```mermaid
flowchart LR
  UI["React UI (Tauri WebView)"] <-->|stdio JSON-RPC| S["Python sidecar"]
  S --> DB[("SQLite: chats, laws, plants")]
  S --> RAG["FTS5 law index Â· TF-IDF LA retriever"]
  S --> OLL["Ollama Â· 127.0.0.1:11434 (workers)"]
  S -.->|only when asked| EXT["Open-Meteo Â· GBIF Â· OSMnx Â· Wikimedia"]
  UI -.->|release check / auto-update| GH["GitHub releases"]
```

## The seven workers

| Worker | Does |
|---|---|
| Supervisor | drafts answers, plans decks |
| Router | classifies intent: law, plant, site, general, web |
| Architect | structured output: documents, PPTX content |
| Judge | validates retrieved context and reranks |
| Scout | reads images: attachments, Wikimedia candidates |
| Scribe | transcribes audio |
| Librarian | embeddings for semantic cache and prompt matching |

Every worker falls back to an installed model. Nothing is downloaded for you.

## What leaves your computer

| When | Where | Data |
|---|---|---|
| Every model call | `127.0.0.1:11434` (Ollama) | prompts and context â€” never leaves the machine |
| Weather question | `api.open-meteo.com` | city coordinates |
| Plant range / GBIF fallback | `api.gbif.org` | species name |
| `/site` | Nominatim + Overpass (OpenStreetMap) | place name or coordinates |
| Web fallback *(on by default; Settings â†’ Advanced)* | web search | the query; results are labelled **Unverified Web Result** and never mixed with local citations |
| PPTX photos | `commons.wikimedia.org` | image query |
| Settings â†’ About | `api.github.com` | release metadata request |
| Auto-update | `releases/latest/download/latest.json` | signed manifest |

No telemetry, no analytics, no accounts. Weather, GBIF and OSMnx fire only when the question needs them; web fallback can be turned off in **Settings â†’ Advanced**.

## Evaluation

The eval suite has 400 golden cases, split into **240 universal** (work out of the box) and **160 data-dependent** (run against open-licence fixture PDFs that ship with the harness).

**Bounded run on V1.3.1 (30 cases): Universal 9/10 (90%) Â· Data-dependent 15/15 (100%).** Five chart-heavy document tests are skipped for the 1.7B eval model and verified manually with `qwen3.5:4b` â€” the generated decks are in the screenshots below. The ADR-153 ship gate is 75% universal (target 85%); the full 400-case re-run is queued and its report will be published.

Run it yourself:

```powershell
python evals/run_evals.py --pack universal --limit 15
python evals/run_evals.py --pack data_dependent --limit 15
```

## Screenshots

| Region confirm (first launch) | Settings â†’ General: your region |
|---|---|
| <img src="docs/assets/region-confirm.png" width="460" alt="Region confirm dialog"> | <img src="docs/assets/settings-region.png" width="460" alt="Settings region row"> |

| Chat with a cited plant answer | Weather card |
|---|---|
| <img src="docs/assets/chat-plant-answer.png" width="460" alt="Plant answer with sources"> | <img src="docs/assets/weather-card.png" width="460" alt="Weather card"> |

| Quality mode | Model Advisor |
|---|---|
| <img src="docs/screenshots/v1.3-models-quality-mode.png" width="460" alt="Quality mode"> | <img src="docs/screenshots/v1.3-models-all-tiers.png" width="460" alt="Model Advisor combos"> |

Generated PPTX (5 slides, English, `qwen3.5:4b`) â€” title, genetic python design, content cards, sources:

<img src="docs/assets/pptx-slide.png" width="720" alt="Generated slide">

## Known limitations

Windows-only; Ollama required; **law library empty by design**; region-neutral but Morocco-tested; 219 of 300 plants (81 pending â€” RHS/Kew bot protection); Subconscious background learning off by default until a soak test; PDF/Word may run longer than a "one-page" ask; the sidecar can stall under load and self-recover; 14 files exceed the 300-line budget (code debt); the installer is unsigned.

The full, honest list: [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## Requirements and hardware

| Tier | Typical hardware | What you get |
|---|---|---|
| Basic | 4 GB VRAM or CPU-only | small models, extractive answers, 1 hero image per deck, no Scout validation |
| Standard | 6â€“8 GB VRAM | richer answers, 2 hero images, Scout validates photos |
| Enhanced | 12 GB+ VRAM | full quality â€” largest workers, 3 hero images, higher Judge pass rate |

Ollama swaps models between workers, so expect 20â€“60 s per deck depending on tier. On 4 GB VRAM or CPU-only, generation can take 60â€“120 s per document. That is the hardware floor, not a bug.

## From source

```powershell
git clone https://github.com/nogic-app/Nogic
cd Nogic
npm --prefix Nogic install
pip install -r backend/requirements.txt   # Python 3.11+
npm --prefix Nogic run tauri dev
```

Dev mode spawns `python ../../backend/main.py`; release mode bundles the frozen sidecar built with PyInstaller (`backend/nogic-backend.spec`).

Tests:

```powershell
python -m unittest backend.test_region_detection backend.test_weather
python -m unittest backend.test_template_registry backend.test_pptx_generation
```

## Documentation

- [User manual](docs/DOCUMENTATION.md) â€” every feature, command and setting
- [Limitations](docs/LIMITATIONS.md) â€” the honest list
- [Release notes V1.3.1](docs/release-notes/V1.3.1.md)
- [Decision records](DECISIONS.md) â€” 150+ ADRs, including [ADR-153: Neutral Region Defaults](docs/planning/v1.3/ADR-153-NEUTRAL-REGION.md)
- [Design system](DESIGN.md) Â· [Project brief](PROJECT.md)
- [Legal safety](docs/LEGAL_SAFETY.md) Â· [Third-party licenses](docs/THIRD_PARTY_LICENSES.md)

## License

[GPL-3.0](LICENSE). Bundled data attributions: Open-Meteo (CC BY 4.0), GBIF (CC BY 4.0), OpenStreetMap (ODbL), Wikimedia Commons photos (per-image licence, credited in the deck), UI fonts (SIL OFL 1.1). Full list: [docs/THIRD_PARTY_LICENSES.md](docs/THIRD_PARTY_LICENSES.md).