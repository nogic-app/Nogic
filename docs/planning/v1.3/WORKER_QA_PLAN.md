# Worker Infrastructure QA Plan

Run these manual checks in the app. Follow the worker trace in the UI and the
VS Code terminal; the terminal prints each worker and action to stderr in
execution order.

## Phase 1: Individual Workers

1. **Librarian (Memory)**
   - Ask: “What is the setback rule in Rabat?”
   - Then ask: “Tell me the Rabat setback rule.”
   - Expected: `[LIBRARIAN] Searching memory...`; the second answer has a
     `Cached` pill.
2. **Architect (Docs)**
   - Attach a PDF and ask: “What is this document about?”
   - Expected: `[ARCHITECT] Reading document...` → `[SUPERVISOR] Drafting...`.
3. **Scout (Vision)**
   - Attach an image of a plant and ask: “What plant is this?”
   - Expected: `[SCOUT] Analyzing image...` → `[SUPERVISOR] Drafting...`.
4. **Scribe (Audio)**
   - Attach an audio file and ask: “What did I say?”
   - Expected: `[SCRIBE] Transcribing audio...` → `[SUPERVISOR] Drafting...`.

## Phase 2: Cooperation

1. **Architect + Scout**
   - Attach a site plan image and a PDF of a law.
   - Ask: “Does this site plan comply with the law in the PDF?”
   - Expected: `[ARCHITECT] Reading document...` →
     `[SCOUT] Analyzing image...` → `[SUPERVISOR] Drafting...`.
2. **Librarian + Router**
   - Ask a plant question.
   - Expected: Router classifies it as `PLANT` → Librarian checks cache →
     Supervisor drafts.

## Phase 3: The Grand Finale (All Workers + DeepThink)

1. Attach an image, a PDF, and an audio file. Turn on **DeepThink** and ask:
   “Read the audio file to understand my constraints, look at the image of my
   site, read the PDF for legal setback rules, and draft a full compliance
   report.”
2. Expected trace:
   `[SCRIBE] Transcribing...` → `[ARCHITECT] Reading...` →
   `[SCOUT] Analyzing...` → `[LIBRARIAN] Searching...` →
   `[SUPERVISOR] Planning...` → `[SUPERVISOR] Drafting...` →
   `[SUPERVISOR] Critiquing...` → `[SUPERVISOR] Revising...`.
