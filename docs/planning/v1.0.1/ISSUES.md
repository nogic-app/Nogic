# ISSUES — Nogic v1.0.1 Beta

**Target:** Hotfix/improvement beta. Reliability and quality, not new pillars.
**Timeline:** ~3 weeks. No hard deadline.
**Theme:** Reliability, error handling, model advice, security, and export quality.
**Out of scope:** Image gen (V2.0), LLM memory extraction (V1.6),
Deep Research skill (V1.6), message editing (V1.6).
**Scope note:** The former PPTX and website items are excluded from v1.0.1;
their detailed notes below are retained for planning history only.

## Severity
- **BLOCKER** — cannot ship without
- **HIGH** — user-facing bug or major missing piece
- **MEDIUM** — quality improvement
- **LOW** — nice-to-have

## Effort
S = <2h · M = 2–8h · L = >8h

---

## Phase A — Foundations
*Blocks B, C, D. Do these first.*

### A1 — Hardware detection [BLOCKER] [M]
Models tab currently uses hardcoded mockup specs. Fixes the honesty
of every model recommendation and the "4GB VRAM floor" promise.

- New Tauri command using `sysinfo` crate: total RAM, available RAM,
  CPU model, OS version. VRAM via NVML (NVIDIA) / WMI (AMD/Intel).
- New Tauri command `get_hardware_info` (Rust, not Python � VRAM requires NVML/WMI). The frontend calls `invoke()` and stores the result in context; B1 will pass the derived tier to the sidecar in the chat payload.
- Cached at app boot, "Refresh" button in Settings → Models.

### A2 — Rotating log file [BLOCKER] [S]
Without persistent logs, bug reports are "it didn't work".
- Write to `%APPDATA%\com.nogic.app\logs\nogic-YYYY-MM-DD.log`.
- Keep 7 days, cap 5 MB per file.
- Sidecar stderr + Rust spawn errors → log.

### A3 — Friendly error taxonomy [HIGH] [M]
Stop showing `os error 232`, `0xc0000409`, etc. raw.
- 5 buckets: NETWORK / MODEL / GPU / DB / FILE.
- Each = calm message + one action button.
- Log raw error first (needs A2), show friendly version.

### A4 — progress.py UTF-8 fix [LOW] [S]
Carried from V1.0. Add `sys.stdout.reconfigure(encoding="utf-8")`.

---

## Phase B — Reliability
*Depends on Phase A.*

### B1 — Small-model adaptation (4GB VRAM floor) [BLOCKER] [L]
The hardware-adaptation promise.

Tier assignment from A1:
- **T1** CPU / <4GB VRAM → 2B q4 (`gemma2:2b`, `qwen2.5:1.5b`)
- **T2** 4–6GB → 3–4B q4 (`llama3.2:3b`, `phi3-mini`)
- **T3** 6–8GB → 4–7B (current `gemma4:e4b`)
- **T4** 8GB+ → current defaults

Context budget per tier:
- T1: law 3, plants 3, num_predict 512
- T2: law 5, plants 4, num_predict 768
- T3+: current (law 8, plants 5, num_predict 1024)

**T1 answer style → extractive** (quoted article + one-line summary,
not free prose). **Visible note** under ticker: `Extractive mode, small model`.

### B2 — Startup health check [HIGH] [S]
Ping sidecar on boot. No answer in 10s → full-screen calm message
with "Copy diagnostics" (needs A2 + E1).

### B3 — Known-issue fixes [HIGH] [M]
From STATE.md / TASKS.md:
- **B3a** Loi 22.80 recueil contamination — add `sub_law` column
  during ingestion; detect recueil structure; tag each article.
- **B3b** Web mode cites numbers not URLs — post-process to append
  a URL footer.
- **B3c** Dev-only callback-id warnings — track promise lifecycles.
- **B3d** Tesseract OCR for scanned PDFs (Loi 36.15, future uploads).

### B4 — Improved Model Advisor [MEDIUM] [M]
Depends on A1 + B1.
- Real detected specs on Models tab, live Refresh.
- Each recommendation → fit badge `fits / tight / won't fit`.
- One-click "Use recommended".
- Pulled/not-pulled state per row.

---

## Phase C — Usage & Benchmark

### C1 — Backend system stats collection [HIGH] [M]
- Rust `get_system_usage` command: CPU %, RAM used/total, VRAM used/total, GPU %.
- One long-lived `sysinfo::System` so CPU deltas are real; NVML is initialized
  once per process.
- VRAM, GPU utilization, and the GPU name are nullable: a machine without an
  NVIDIA GPU reports `null`, never a fabricated 0%.
- Sidecar `get_loaded_models` (`ollama.ps()`) reports which models are actually
  loaded, so the UI never assumes.

### C2 — Settings → Usage dashboard [HIGH] [M]
- 2 s poll with the active model, a real Loaded/Not loaded pill, and the GPU
  name plus VRAM/RAM specs.
- Real CPU/GPU/RAM/VRAM progress bars; unmeasurable values render as "—".
- "Last answer" stats and a "Run speed test" button that measures TTFT and
  tokens/second through a real streaming `ollama.chat` call.

### C3 — Sidebar usage widget [MEDIUM] [S]
- 5 s poll with two mini bars (VRAM, RAM) and real GB values.
- Hover popover with CPU/GPU/RAM/VRAM and an "Open usage →" link.
- VRAM bar turns `--warning` above 80 %; VRAM reports 0 GB while no model is
  loaded.

---

## Phase D — Exports & Skills

### D1 — Share/memo template improvements [HIGH] [M]
- Typographic cover (wordmark, chat title, date).
- Page numbers + footer on every page.
- Split `memo_layout.py` → `memo_layout_pdf.py` + `memo_layout_docx.py`
  to stay under 300 lines.

### D2 — Presentation Deck (PPTX) skill [DEFERRED — OUT OF SCOPE]
Retained from the prior backlog for future planning; not part of v1.0.1.
- New action `generate_skill(format="pptx")`.
- New `backend/skills/pptx_generator.py` using `python-pptx`.
- Template: Cover → Site (map screenshot + coords) → Legal constraints
  (bullets from `sources`) → Plant palette (table from `plant_data`) →
  2–3 content slides (LLM bullets, max 3/slide) → Closing.
- `+` menu: new **Presentation** option.
- Saved to `Documents\Nogic Exports\`.

### D3 — Comparison Matrix (hidden skill) [MEDIUM] [M]
Not in `+` menu. Contextual only.

- **Detection**: after assistant answer, if `plant_data.length >= 2`
  OR `sources.length >= 2` OR user message contains
  `compare / vs / difference / which is better / which one`.
- **UX**: quiet inline link under the Sources footer:
  `Compare these 4 plants →` (12px, `--text-secondary`).
- **Click**: sends `generate_comparison` with the item list.
- **Output**: plants → XLSX · laws → PDF table · mixed → PDF sections.

### D4 — /site in exports [MEDIUM] [S]
- Memo already has `Site Context` section (ADR-038).
- Add inline map thumbnail (static OSM image or Leaflet → PNG).
- Add "Open in OpenStreetMap" link.

### D5 — Memo template variants [MEDIUM] [M]
Not skills — layout presets on the same renderer.
- New param `layout: "default" | "legal_ref" | "checklist" | "client_summary"`.
- Share menu → "Export as..." submenu.

---

## Phase E — Polish

### E1 — Report a problem with diagnostics [HIGH] [M]
Currently just opens GitHub issues. Add:
- "Copy system info" (OS, RAM, VRAM, model, version → clipboard).
- "Open log folder".
- "Export diagnostics bundle" (zips logs + hardware snapshot).
- "Open GitHub issue" at `github.com/nogic-app/nogic/issues/new`
  with diagnostics already in clipboard.
- Depends on A1 + A2.

### E2 — In-app changelog [MEDIUM] [S]
- `CHANGELOG.md` at repo root.
- On first launch after version change, modal with "What's new in v1.0.1".
- `☐ Don't show again` → `settings.seen_changelog_v1_0_1 = true`.

### E3 — Auto-update notification [MEDIUM] [S]
- Boot + every 24h: `api.github.com/repos/nogic-app/nogic/releases/latest`.
- If tag ≠ current, badge on Settings icon, panel in About with
  "V1.6 is available → Download from GitHub".
- No auto-install. Just notification.

### E4 — Expanded keyboard shortcuts [LOW] [S]
- `Ctrl+K` — command palette (chats, settings, skills, commands).
- `Ctrl+Shift+N` — new project.
- `Ctrl+E` — export menu.
- `Ctrl+/` — help.
- Keep existing `Ctrl+,` / `Ctrl+L` / `Ctrl+N`.

### E5 — UI glitch fixes [MEDIUM] [M]
- Long chat title truncation (breaks sidebar).
- RTL edge cases in new components (usage dashboard, sidebar usage widget).
- Sources-footer overlap regression check.
- Composer height on windows <900px wide.
- Scroll position preservation on chat switch.

### E6 — Settings polish [LOW] [S]
- Real hardware specs on Models tab (A1).
- Model Advisor fit badges (B4).
- "What's new" link next to version in About.

---

## Phase F — Website (deferred; out of scope for v1.0.1)

### F1 — GitHub Pages landing page [MEDIUM] [M]
- Free Pages site (main branch /docs or gh-pages).
- Single-page template, hero + screenshots + "Download for Windows"
  → latest release + "Why Nogic?" + "Built on Honesty" GEO section.
- Footer (GPL-3.0, credits).

### F2 — GEO content [MEDIUM] [S]
- Blog post / GitHub wiki: "Best Local-First AI Tools for Landscape
  Architects in 2026".
- JSON-LD `SoftwareApplication` schema on website.
- Post-launch: r/LandscapeArchitecture, r/opensource, Hacker News, PH.

---

## Deferred (do not lose)

- **Deep Research Report skill** — multi-step web + local research.
  Was considered for V1.5, dropped for scope. → V1.6
- **LLM memory extraction** — extract facts/preferences from chats. → V1.6
- **Message editing** — edit sent + re-run pipeline. → V1.6
- **Auto-update install** (not just notification). → V1.6
- **Code signing** — SignPath.io free tier for open source. → V1.6
- **15-question golden evals** (law + plants). → V1.6
- **CAD/GIS recipe runner**. → V2.0
- **Image generation skill**. → V2.0

---

## Phase summary

| Phase | Items | Sessions (est.) |
|---|---|---|
| A — Foundations | A1–A4 | 2–3 |
| B — Reliability | B1–B4 | 3–4 |
| C — Security & Identity | C1–C3 | 2–3 |
| D — Exports & Skills | D1–D5 | 3–4 |
| E — Polish | E1–E6 | 2–3 |
| F — Website | F1–F2 | 1–2 |

**Total:** ~13–19 sessions. ~3 weeks at your pace.
