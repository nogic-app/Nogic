# Nogic — Project Brief (v0)

## Vision
Nogic is a local-first AI colleague for landscape architecture. It runs on
the user's machine, uses a local model via Ollama, and answers questions
about landscape law and plants by citing its sources — never by memory.
It is open-source (GPL-3.0), non-commercial, and built around one promise:
honesty over fluency.

The app is built for landscape practitioners anywhere. **V1.3.0 ships
region-neutral by default:** the app detects your region from your OS
and asks you to confirm on first launch, then uses that region for
plant, law, and weather defaults. The architecture treats regions as
data, not code — law libraries and plant databases are pluggable.
Users add their own law PDFs via `/add-law`; the app ships with 300
universally-cited landscape species and users add region-specific
plants via `/add-plant`. Global by default, honest about what ships.

## Non-negotiables
1. Local-first. Web fallback for missing law/plant answers is controlled by
   Settings → Advanced and is on by default in v1.3; onboarding explains this,
   and users can turn it off. The About page checks GitHub for release
   metadata; diagnostics are sent only after the user explicitly reports a
   problem.
2. Cite or refuse. Law answers quote an indexed article with a PDF page.
   Plant answers come from the verified table. Missing data → say so calmly.
3. Provenance per field. Every plant row carries source URL + verbatim quote
   per field. No silent fills.
4. Nothing autonomous. Every write (plant table, files) is behind an approval card.
5. Hardware is the floor. Detect, recommend, never assume. Small models must
   work; the app carries reasoning load in code (retrieval, templates, validation).
6. No telemetry. Diagnostics only on explicit user action.

## North-star workflow ("The site memo")
A student opens a project for a site in Rabat.
1. Asks a law question → gets a cited article with a clickable PDF page.
2. Asks for native, low-water plants for a dry slope → gets 5 candidates
   from the verified table with Latin names and water needs.
3. Exports a one-page PDF memo: law quote, plant list, site reference.
If this works end-to-end honestly, v1.0 is done.

## Version plan
- **v1.0.0** (shipped): The MVP. Honest chat, law RAG, plant RAG,
  site analysis, AI Skills, Settings, first-run wizard.
- **v1.0.1 Beta** (shipped hotfix): A reliability and first-run correction
  release covering the Model Advisor, dynamic hardware detection, the
  onboarding splash, and diagnostics. See HOTFIX_v1.0.1.md.
- **v1.1.0 Beta** (feature-complete; ready for pre-release build):
  Reliability & Model Advisor, startup health checks, honest web sources,
  error polishing, and expanded user controls. See TASKS_V1.1.md.
- **v2.0** (future): The hands. CAD/GIS recipe runner, image
  generation, auto-update install, code signing.

## Slices
- Slice 0 — Honest chat (~3–4 sessions)
    App launches. Streams from local model. Refuses to invent facts.
    Settings and chats persist in SQLite. No plants, no law, no PDF.
- Slice 1 — Law that cites (~6–8 sessions)
    Loi 12.90 (AR, consolidated 2024). Per-page quality gate on PDF text
    extraction. FTS5 index. Citation guard. 15-question golden set.
- Slice 2 — Plants that don't lie (~6–8 sessions)
    20 verified species with provenance fields. Not-in-table rule enforced.
    15-question golden set.
- Slice 3 — The site memo (~4–5 sessions)
    North-star workflow end-to-end. PDF export with citations and plant list.
    Eval suite green. Ship v1.0.

Target: ~3–4 months to v1.0 at 8–12 hours/week, solo with agents.
No deadline pressure — but every slice must be demoable.

## Tech stack (locked, revisit only by ADR)
- Desktop shell: Tauri 2 (Rust). Modern UI, small footprint, future phone path.
- Frontend: React 19 + TypeScript + Vite + Tailwind CSS.
- Sidecar: Python 3.11+, bundled. Communicates over stdio JSON-RPC, not HTTP.
- Model runtime: Ollama, abstracted behind an OpenAI-compatible interface.
- Persistence: SQLite (single file, WAL mode). No localStorage, no parallel JSON.
- Package managers: npm (JS), pip + requirements.txt (Python). package-lock.json and requirements.txt are committed.
- UI tokens: see DESIGN.md.

## Repository conventions
- Every file ≤ 300 lines. Enforced by pre-commit.
- TypeScript strict mode. Python typed (mypy in CI).
- Formatters: Prettier (JS) + Ruff (Python).
- Commits: small, named, one idea each. Never `git add -A`.
- Tests: unit (<10s), integration (<30s), evals (<3 min). All run before commit.

## Handover ritual
At the start of every new chat with the assistant, paste:

    Read in this order: PROJECT.md (whole), STATE.md (whole),
    DECISIONS.md (last 5 entries), DESIGN.md (whole),
    docs/chats/ (the two most recent, skim).
    Skip CODE_MAP.md unless you need file-level detail.

    Today's goal: [one sentence].

    Constraints in priority order: [1–3 from this file].

    Before writing any code, confirm you've read the files by answering
    three questions: what is the current slice, what is the north-star
    workflow, what is the most recent decision? Then propose the
    smallest next step.

## Explicitly OUT of scope for v1.0
- CAD/GIS integration (post-v1.0, as structured recipe runner).
- Phone client.
- Multi-user or cloud sync.
- Vector database / RAG beyond FTS5.
- Vision PDF analysis. (Document uploads for text extraction only.)
- Plugin system.
- Auto-update.
- 451-plant database (start with 20 verified).
- Darija chat (test after v1.0).