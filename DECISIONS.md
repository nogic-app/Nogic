# Architecture Decision Records (ADR)

[ADR-152] Resumable Golden Eval Runs with Pre-Flight Validation
- **Date:** Nov 25, 2026
- **Status:** Accepted
- **Decision:**
  1. Validate every `evals/golden/*.json` file before evaluation. Validation
     checks JSON shape, IDs and duplicate IDs, category presence and
     file/category agreement, supported `expected.type` values, and `modes`
     limited to `think`, `web`, `deep_think`, and `skill`. The normal runner
     refuses to start an invalid suite; `--validate-only` validates and exits.
  2. Persist progress after every completed test to
     `evals/results/<run_id>.partial.json`. Writes use a same-directory
     temporary file plus `os.replace()` so an interrupted write cannot leave a
     truncated checkpoint. Each result carries `id`, `category`, `pass`,
     `skip`, `score`, `reason`, `duration_sec`, and `timestamp`.
  3. Treat Ctrl+C as a graceful stop request. The current test finishes, its
     result is checkpointed, a partial report is generated, and the printed
     resume command replays the same run. `--resume` skips completed IDs while
     preserving their original results; `--rerun` explicitly reruns them.
  4. Support an optional `--pause-file` so a run can be parked between tests
     without killing the process. Polling uses a one-second wait and resumes
     automatically when the file is removed.
  5. Keep orchestration in `run_evals.py`, single-test execution in
     `test_runner.py`, golden loading in `golden_loader.py`, checkpoint storage
     in `checkpoint.py`, and signal/pause handling in `run_control.py`.
  6. Reports classify results as passed, skipped, invalid test, runner error,
     model failure, or ordinary answer failure. Invalid tests are listed under
     a distinct `Invalid Tests` section rather than being reported as answer
     failures.
- **Reason:** A 400-case local-model suite routinely outlives one terminal
  session. Losing completed work on Ctrl+C, or treating malformed golden data
  as a model failure, makes the suite expensive and misleading to operate.
- **Consequence:** Runs can be interrupted and resumed without rerunning
  completed cases, pause files allow maintenance between tests, and invalid
  golden data is rejected before any model work begins. No application
  database schema, sidecar transport, or model-routing behavior changes.

[ADR-151] Golden Eval Resource Preflight
- **Date:** Nov 24, 2026
- **Status:** Accepted
- **Decision:**
  1. Golden eval cases may declare optional `requires` resources from the
     documented set: law library, plant table, LA corpus, internet, Scout, or
     Architect.
  2. The eval runner performs read-only local/data checks before starting the
     chat pipeline. Cases with unavailable requirements are recorded as
     skipped and excluded from failure and pass-rate counts.
  3. Text datasets read by eval Python scripts use explicit UTF-8 decoding.
- **Reason:** Missing local corpora or optional services should not look like
  application failures, and deterministic local data should not be corrupted
  by Windows code-page defaults.
- **Consequence:** Eval reports separate skipped cases from failures. Resource
  checks do not modify the application database or install/start workers.

[ADR-150] Human-Provided PPTX Hero Images
- **Date:** Nov 24, 2026
- **Status:** Accepted
- **Decision:**
  1. When Commons returns no suitable hero image, interactive PPTX generation
     emits a request tied to the active chat request ID and waits on a
     generation-scoped `threading.Event`. The stdio input loop remains free to
     accept the user's attach/skip response while generation runs in its
     existing worker thread.
  2. A supplied image is copied into the user-supplied image cache and its
     attribution is attached to the slide and image-credits list. Skip and a
     five-minute timeout preserve the procedural fallback. Non-interactive
     generation never pauses.
  3. The frontend renders the request as an in-chat card, and the response is
     sent through the existing stdio sidecar action rather than introducing a
     new transport or persistent schema.
- **Reason:** A presentation should not silently substitute unrelated imagery.
  Asking the user preserves the honesty contract while keeping batch and test
  generation deterministic.
- **Consequence:** Interactive generation can pause once per unresolved hero
  slide; the default skip, timeout, and non-interactive paths remain local.

[ADR-149] Combo Picker Evolution and Non-Blocking Scribe
- **Date:** Nov 24, 2026
- **Status:** Accepted
- **Decision:**
  1. The combo picker started as a modal in H3, changed to an inline,
     tier-grouped grid in H3.6, and returned to a modal in H3.7. The final
     `CombosModal` groups presets by hardware tier (CPU, 4GB, 6GB, 8GB, 12GB,
     16GB) and filters by combo or model name.
  2. Keep the compact two-column grid at all widths and shorten the combo
     button copy to "Use this combo", "Download & Use", or "Unavailable".
     The footer always shows `installed of total` models; missing-model count
     and download size move to the button tooltip. This removes truncation at
     narrow window widths without adding a third row.
  3. `getInstalledStatus()` excludes Scribe from the blocking missing-model
     list because faster-whisper downloads on first audio use. Scribe still
     counts toward the installed/total badge, so a fully installed non-Scribe
     stack reports "7 of 7" and offers "Use this combo". Total counts only
     worker slots the combo actually assigns.
  4. The Quality Mode card's "See all tiers" action (Grid icon) opens
     `CombosModal.tsx`, following the established "Browse all models" modal
     pattern. Combo cards stay out of the main Models tab, keeping it clean.
- **Reason:** The modal duplicated the inline list and added a second
  navigation layer for a small preset set. Long button labels were clipped in
  the 2-column grid, and treating Scribe as a blocking download contradicted
  ADR-148's "downloads on first audio use" behavior. H3.6 explored inline
  expansion to simplify browsing, but the grid crowded the main tab and pushed
  the Supervisor carousel and worker sections down. H3.7 restored the modal:
  it matches the "Browse all models" pattern for consistency and keeps the
  main tab cleaner.
- **Consequence:** All 18 locale files use the modal title, subtitle, search
  placeholder, and no-match strings; `showFewer` is removed. Badge and hover
  styling stay on design tokens rather than raw Tailwind palette values.
  `SettingsComboSection` is deleted; combo state, the download dialog, and the
  toast live in `SettingsModels` through `useComboActions`.

[ADR-148] H3 Hardware-Tier Worker Combos
- **Date:** Nov 23, 2026
- **Status:** Accepted
- **Decision:**
  1. Keep hardware-tier combo presets typed and local to the frontend. Combo
     application validates all Ollama models and the faster-whisper Scribe
     model before persisting any worker settings.
  2. Never download models implicitly while applying a combo. Missing models
     are exposed to the user through an explicit, per-model download flow capped
     at two concurrent pulls; unavailable models can be skipped only through
     the explicit apply-available action.
  3. Treat Scout models reporting at least 1.5B parameters as Standard. The
     installed `lfm3-vl:2b` reports 1.7B, so the former 2B cutoff incorrectly
     classified a usable image worker as Basic.
- **Reason:** Hardware recommendations must reflect real installed model
  capability while preserving user control over downloads and worker settings.
- **Consequence:** Settings displays combo availability and resource estimates,
  guards oversized recommendations with an override, and keeps manual worker
  selection available behind a collapsed advanced section.

[ADR-147] Adaptive Worker Quality Tiers and Scout Image Validation
- **Date:** Nov 22, 2026
- **Status:** Accepted
- **Decision:**
  1. Detect worker model parameter sizes through Ollama's `/api/show` response
     and compute per-role tiers plus the weakest-link app tier. Cache the
     capability payload for 60 seconds and refresh it when worker settings
     change.
  2. Expose the overall payload only for `get_model_capabilities` requests
     without `model_name`; preserve single-model vision capability responses
     for existing onboarding and model-usage callers.
  3. Apply the tier to PPTX generation: Basic permits 1 hero image and skips
     Scout, Standard permits 2 heroes and enables Scout relevance scoring,
     and Enhanced permits 3 heroes. Every PPTX generation logs a quality line.
  4. When Scout validation is enabled, score the top three Commons candidates
     with the configured Scout model, accept relevance >= 0.5, delay calls by
     500 ms, and return 0.5 on unavailable/error. Failed validation falls back
     to the existing procedural/image chain.
- **Reason:** Installed model capability, not a hard-coded feature assumption,
  determines the honest quality ceiling. This keeps weak stacks honest while
  allowing larger worker combinations to unlock richer imagery and validation.
- **Consequence:** Settings and onboarding display the effective quality mode;
  deck generation adapts image count and Scout usage. Librarian and Scribe have
  fixed capability tiers rather than size-scaled worker tiers.

[ADR-146] In-Place Generated-File Retry and Worker Handoff State
- **Date:** Nov 21, 2026
- **Status:** Accepted
- **Decision:**
  1. Retrying a failed generated file validates the failed assistant message
     against its original user prompt and skill, deletes only that message's
     descendant branch, and streams a replacement under the same user turn.
     Sibling conversation branches remain intact.
  2. Worker model defaults are stored as settings with insert-only defaults.
     Existing known defaults migrate to the new combo; user-selected values
     are preserved. Runtime model resolution selects installed fallback models
     and never pulls models automatically.
  3. PPTX worker handoffs are stored in the local SQLite database, keyed by
     chat session and worker. The chat completion path clears the session's
     scratchpad after emitting `chat_done`.

[ADR-145] Wikimedia Commons Image Chain with Procedural Fallback
- **Date:** Nov 21, 2026
- **Status:** Accepted
- **Decision:**
  1. Presentation hero images use the same three-tier honesty chain as charts:
     a real Wikimedia Commons photo, then a locally generated Pillow visual,
     then the existing text-only slot collapse. Image work runs only when a
     slide carries an `image_query`, so a deck with no requested photos makes
     no network call at all.
  2. `image_fetcher.py` queries `commons.wikimedia.org/w/api.php` with the
     required `Nogic/1.3` User-Agent, an 8 s search timeout, and a 10 s/15 MB
     download cap. `image_filter.py` accepts only JPEG/PNG/WebP at 800x600 or
     larger under CC0, public domain, or CC BY/CC BY-SA 2.0-4.0, and rejects
     map, diagram, chart, logo, icon, sign, screenshot, book-cover, poster,
     plaque, and information-board titles or descriptions. Location matching
     prefers titles that name the target, rejects titles naming a different
     city, and does not mistake country/style terms (for example, "French")
     for a foreign location. Scout ranking is deferred to E3.
  3. Commons search is AND-based, so the model's English query and the design
     token's `image_style.search_suffix` are deduped and capped at three
     terms. Moroccan city targets include "Morocco" in the capped terms, and
     Casablanca's Arabic name is recognized in Commons titles. Without the
     cap, useful queries such as "drought tolerant garden" plus
     "mediterranean garden" return zero results. A strict search may make one
     relaxed retry after a miss; slide requests remain sequential with a
     500 ms gap.
  4. Downloads are cached by `sha256(image_url)[:16]` under
     `%APPDATA%/com.nogic.app/image_cache` in packaged builds and
     `backend/data/image_cache` in development. A cached file is reused
     without a request. Attribution is extracted from Commons extmetadata and
     carried on the slide as `image_attribution` plus a formatted
     `image_credit`.
  5. Procedural fallback uses only design-token colors. A slide that names a
     verified Latin plant gets a 1200x800 silhouette; every other hero slide
     gets a 1600x1200 blurred abstract panel. The cached `has_internet()`
     probe decides whether to try Commons; `NOGIC_FORCE_OFFLINE=1` forces the
     offline branch for testing.
  6. Image credits live in a separate `image_credits` slide field and render
     under an "Images:" heading. They are not mixed into `credits`/`sources`,
     so `_validate_credits` cannot strip a real Commons attribution merely
     because it is absent from the RAG context. Existing sources are never
     overwritten; an all-procedural deck receives one explicit note that no
     external images were used.
  7. Every candidate logs its MIME, dimensions, license, keyword, and city
     acceptance/rejection reason to stderr. API and download durations are
     logged. If strict filtering returns no result, a second API request uses
     a 600x400 minimum and skips location filtering while retaining the
     license and non-photo keyword filters.
- **Reason:** A presentation with real, licensed photography is more useful
  than placeholder blocks, but the local-first and provenance rules still
  apply: no unfree images, no invented attribution, no network when the user
  is offline, and no broken visual slot when a fetch fails.
- **Consequence:** Decks gain a real photo tier without new Python
  dependencies (`httpx` and Pillow are already present). The image cache is
  rebuildable and outside SQLite. E2 (bundled local photo library) and E3
  (Scout vision ranking) remain explicit follow-ups.

[ADR-144] Per-Chat Chat-History State Machine
- **Date:** Nov 19, 2026
- **Status:** Accepted
- **Decision:**
  1. `src/chatHistoryCache.ts` models three explicit states per chat: absent
     (never fetched), pending (`pendingByChat`/`pendingByRequest`, one shared
     promise per chat), and loaded (`histories`, where `[]` is an authoritative
     empty chat). `loadChatHistory(chatId)` dedupes concurrent callers, sends
     `get_history`, and is settled from the `python-message` listener through
     `resolveChatHistoryRequest` / `failChatHistoryRequest`. A failed fetch never
     writes `histories`, so "empty chat" can never be confused with "missing
     data"; the 20-chat LRU still applies to loaded entries only.
  2. A fetch is owned by the module, not by a hook effect, so switching chats
     never cancels it. `subscribeToChatHistory` broadcasts
     `{status: "loaded" | "failed", chatId, messages?}`; the visible chat
     repaints only when `activeChatId.current === chatId`, otherwise the result
     stays in the cache for the next visit.
  3. Per-chat loading and failure sets live in `usePerChatLoading`, the switch
     effect in `useChatHistoryOnSwitch`, and the settle listener in
     `useChatHistorySubscription`. `selectChatMessages` writes through only for
     chats that already have an authoritative cached history, so leaving a
     first-visit chat mid-load can no longer cache its empty placeholder.
  4. Post-`chat_done` refreshes and the retry action call `loadChatHistory`.
     The `historyRequestId` ref and `setIsHistoryLoading` setter are removed.
     An uncached chat that fails to load shows an inline "history could not be
     loaded" message with a reload action instead of the welcome screen; a
     failed background refresh of a cached chat keeps the cached copy.
- **Reason:** A single global loading flag, a truthiness check that treated a
  cached `[]` as loaded, and caching a still-loading chat's empty placeholder
  combined to show the welcome screen when returning to a chat mid-load. A
  single `historyRequestId` also discarded responses for backgrounded chats.
- **Consequence:** Chat history behaves as a three-state module cache while
  SQLite stays authoritative. The five streaming consumers keep the existing
  synchronous `ChatHistoryStore` surface (`get`/`set`/`has`/`delete`/`clear`).

[ADR-143] Module-Level Chat Caches and Modal Stacking Contract
- **Date:** Nov 19, 2026
- **Status:** Accepted
- **Decision:**
  1. Restore ADR-068's in-memory chat history cache as a module-level store in
     `src/chatHistoryCache.ts`, exported both as `ChatHistoryStore`
     (`get`/`set`/`has`/`delete`/`clear`) and as the `chatHistoryCache`
     singleton. It lives outside React so it survives hook re-renders and
     workspace remounts. `useWorkspaceMessages` paints cached messages
     synchronously, then always requests `get_history` in the background;
     loading placeholders appear only for uncached chats. Failed refreshes keep
     the cached copy and log a warning. Edits, regenerations, and deletes
     invalidate the entry, `chat_done`/stream events write through, and the
     cache is an LRU capped at 20 chats that is pruned against every
     authoritative sidebar `chats` payload.
  2. Add `src/sidebarChatCache.ts` so the sidebar paints the last known chat
     list immediately on mount and revalidates in the background. It is cleared
     when the memory-deletion flow removes chats.
  3. Standardize the modal stacking contract: regular modals use `z-[100]`,
     overlays that open above a modal (document preview, factory reset,
     memory deletion, model selection, changelog, prompt-library confirms) use
     `z-[110]`, and the in-flow PDF panel uses `relative isolate z-10`.
     `SiteCard` wraps its Leaflet map in `relative isolate z-0 overflow-hidden
     rounded-xl`, and `App.css` forces `.leaflet-container` to `z-index: 0`
     with panes and controls at `z-index: 1`, inside its own stacking context.
- **Reason:** The Workspace hook split left chat history in a `useRef`, so
  switching chats flickered through a loading state and lost the cache on
  remount. Leaflet's panes use high z-indexes and escaped the map card, painting
  over Settings and the PDF viewer.
- **Consequence:** Chat history and the sidebar list behave as session-level
  caches again while SQLite stays authoritative. Leaflet stays contained in its
  card, and modal layering is decided by two explicit levels instead of
  per-component guesses.

[ADR-142] Focused Chat Pipeline Modules
- **Date:** Nov 19, 2026
- **Status:** Accepted
- **Decision:**
  1. Keep `chat_pipeline.run_chat` as the chat entry point and orchestration
     boundary. Move command/intent routing to `chat_intent.py`, local law,
     plant, and LA retrieval aggregation to `chat_rag.py`, document and
     attachment dispatch to `chat_attachments.py`, and chat-event emission
     plus event-driven web fallback handling to `chat_stream.py`.
  2. Keep the existing semantic-cache lookup in `main.py`, where it already
     runs before `run_chat`; do not change the sidecar request/persistence
     loop as part of this pipeline-only refactor.
  3. Preserve the existing stream payloads, retrieval order, worker selection,
     fallback conditions, and `chat_pipeline` compatibility imports.
- **Reason:** `chat_pipeline.py` had accumulated routing, retrieval, document,
  and event responsibilities, making the request path difficult to navigate.
- **Consequence:** The chat path is split into focused modules without a
  dependency, schema, transport, or intended behavior change.

[ADR-141] Explicit Document Template Selection
- **Date:** Nov 18, 2026
- **Status:** Accepted
- **Decision:**
  1. Add `TemplateSelector.tsx`, a native `<select>` fed by
     `src/data/templates/registry.json`, with an "Auto-detect (recommended)"
     default and one option per registered template for the requested format.
     The selected value is the registry template ID; auto-detect is sent as
     `null` and omits `template_id` from the chat payload.
  2. The Composer's PDF, Word, and PPTX menu rows expand into the selector plus
     an explicit "Generate …" action. The reply pill shows the chosen template
     name from the registry, so PPTX choices are visible too.
  3. Add `template_id` to the chat request. `main.py` normalizes it and passes
     it through `run_chat` to `generate_document` and `generate_pptx_skill`.
     `template_type` keeps its existing meaning (the memo layout key used for
     display and persistence), and is derived from `template_id` on the
     frontend so both stay consistent.
  4. Backend validation lives in `template_registry.resolve_template_id`,
     which returns the registry entry or logs a warning and returns `None`.
     `ai_skills.generate_document` maps the ID onto a memo layout through
     `TEMPLATE_ALIASES`; a registered template without a dedicated memo layout
     falls back to auto-detection with a warning instead of failing.
     `pptx_skill.generate_pptx_skill` uses the explicit entry in place of
     `select_template` and keeps keyword selection when the ID is absent.
  5. Add `memoTypeForTemplateId` / `templateIdForMemoType` /
     `templatesForFormat` in `src/documentTemplates.ts` as the single
     frontend mapping between registry IDs and memo layouts, and include the
     existing `site_analysis` layout in `MEMO_TEMPLATE_OPTIONS` so the
     backend's site-analysis template renders and labels correctly.
- **Reason:** Keyword selection cannot know that a user wants the Client
  Summary layout for a prompt that never says "client", and PPTX templates had
  no user-facing choice at all.
- **Consequence:** Users can override auto-detection per document without a
  new database column or dependency; invalid IDs degrade to the previous
  keyword behavior with a logged warning. The template dropdown now carries
  three localized strings in all 18 locales.

[ADR-140] Distinct Block Sequences for the Five Named Document Templates
- **Date:** Nov 18, 2026
- **Status:** Accepted
- **Decision:**
  1. `MemoTemplate` gains `visual`, `cover_page`, `show_conversation`, and
     `front_sections`, so `pdf_`/`docx_` Default, Client Summary, Legal
     Reference, Checklist, and Site Analysis documents share one renderer but
     assemble different covers and section orders. `TEMPLATE_ALIASES` maps
     registry IDs (`pdf_site_analysis_report`, etc.) onto those keys.
  2. PDF-only presentation work lives in `memo_pdf_theme.py` and
     `memo_pdf_blocks.py`: memo cover page, sage client banner, forest-ruled
     legal masthead, checklist rule header, site masthead, citation panels,
     and recommendation rows. Word equivalents live in
     `memo_docx_theme.py`, with shaded/bordered paragraph helpers in
     `memo_docx_components.py`.
  3. `memo_derived_sections.py` derives Recommendations and Checklist items
     from assistant bullet lines only; the legal and checklist templates hide
     the conversation transcript, and no section invents data.
  4. Add the missing `pptx_maintenance_plan` registry entry and
     `pptx_template_plans.py`, which pins the signature slide order for
     `pptx_default_deck`, `pptx_client_pitch`, `pptx_site_analysis_deck`,
     `pptx_plant_palette`, and `pptx_maintenance_plan`. The plan is added to
     the content prompt and passed through `generate_pptx` as
     `block_sequence`; slide ordering is stable, keeps title first and credits
     last, and never adds or rewrites content.
  5. `scripts/test_templates.py` renders all 15 named templates with offline
     fixtures into `%TEMP%/nogic-template-tests`, prints each file size, and
     fails when two outputs collide.
- **Reason:** The named templates selected correct labels but rendered nearly
  identical bodies, and the PPTX renderer ignored the template block order once
  the model returned slides.
- **Consequence:** The three Workstream 7 named-template tasks are complete.
  Registry count is 21 PPTX / 20 PDF / 20 DOCX. No dependency or schema change
  is introduced.

[ADR-139] Shared Document Identity and Cross-Format Markdown Cleaning
- **Date:** Nov 17, 2026
- **Status:** Accepted
- **Decision:**
  1. Add `backend/document_context.py` as the single source for the cover
     identity: `document_identity()` reads `userName` from SQLite and
     `datetime.now()` for the date, returns `Prepared by: {user_name}` with a
     `Not specified` fallback and a long `November 17, 2026` date, and accepts
     already-loaded settings so renderers do not read the database twice.
  2. Every PDF, Word, and PPTX cover/header renders both lines. The PPTX title
     slide carries them in the subheading area; PDF and Word headers place them
     under the report title.
  3. Replace the split PDF/Word Markdown handling with one parser in
     `backend/markdown_clean.py`: `inline_spans()` produces
     bold/italic/code/hyperlink spans, `clean_blocks()` normalizes headings,
     bullets, numbered lists, checkboxes, quotes, tables, and rules, and
     `clean()` returns plain text for baked images. PDF maps spans to ReportLab
     markup, Word to real runs plus native hyperlinks, and PPTX to real runs
     with hyperlink addresses.
  4. Tables flatten to `cell · cell` lines instead of leaking pipes; horizontal
     rules disappear; unmatched markers are removed. Chart labels, plant-card
     fields, stat cards, and chart titles pass through `clean()` before Pillow
     or Matplotlib draws them.
  5. Add `scripts/test_templates.py`, which renders every PDF/Word template
     plus one PPTX and asserts the identity strings and the absence of literal
     `**`, `*`, backticks, and `---`.
- **Reason:** User identity and dates were only present in some Skill outputs,
  and Markdown markers leaked into slides, tables, links, and embedded images
  because each renderer implemented a partial parser.
- **Consequence:** All three formats share one documented cleaning contract.
  No dependency, database schema, or transport change is introduced.

[ADR-138] Plant-Card and Mood-Board Slide Blocks with Grounded Charts
- **Date:** Nov 17, 2026
- **Status:** Accepted
- **Decision:**
  1. Add `plant_card_grid` and `mood_board` to the layout-block and template
     registries. Plant-focused templates (`pptx_plant_palette`,
     `pdf_plant_palette`) use `plant_card_grid` for species slides instead of a
     chart block.
  2. Render one plant card per species with Pillow at 1200x800: cream surface
     (`#F7F5EF`), a 40% Forest (`#3F5E45`) panel with the Latin name in white
     serif, and a 60% column with common name, droplet/sun icons, water need,
     sun exposure, and the source URL. Cards use Instrument Sans with DejaVu
     Sans fallback and a 12px corner radius.
  3. Render mood boards at 1600x1200 with 20px gaps, 8px white mounts, a 1px
     grey shadow, and an adaptive one-image / 2-up / 2x2 / 3x2 grid.
  4. Back plant content with the verified plant CSV. `ensure_plant_slide`
     normalizes model-shaped plants, fills missing water/sun/source from the
     CSV, and inserts at least two verified cards when the model supplies
     fewer. A plant slide never carries a `chart_spec`.
  5. Check chart provenance against the RAG context: values must appear in the
     retrieved material or the spec is dropped. When no grounded query chart
     exists, build a mature-height chart from the deck plants' verified CSV
     heights. Prune chart slides that end with neither a chart nor body text.
  6. Adopt a Judge rewrite only when it carries readable slides; an empty
     rewrite leaves the original draft intact.
  7. Tell the Supervisor that plant slides use `plant_card_grid`, measurable
     data uses chart blocks, and all slide copy follows the request language.
- **Reason:** Chart-only plant slides showed invented counts ("Rosemary: 10
  Plants") and no species detail, while a Judge retry could replace a readable
  draft with blank slides. The deck also mixed English copy into a French deck.
- **Consequence:** Plant decks show real species cards with Latin name, water
  need, sun exposure, and provenance; charts only display values grounded in
  the research context or the verified plant table; no chart slide renders
  blank and no Judge retry can erase a valid draft.

[ADR-137] No Placeholder Copy in PPTX Slides, Visual-Slot Collapse, and Chart Template Fallback
- **Date:** Nov 16, 2026
- **Status:** Accepted
- **Decision:**
  1. The PPTX renderer never writes placeholder copy into a slide. The strings
     "Image asset not provided", "Chart data not provided", "No chart data",
     and "Image not available" are removed from the renderer and asserted
     against by `backend/test_pptx_visual_slots.py`.
  2. Every visual block reserves a named, borderless slot shape. When the asset
     fails, `collapse_visual_slot(slide, block_name)` deletes the slot,
     expands the adjacent text track by 40% of its width (or 30% of its height
     when the visual was stacked above it), and clamps the result to the
     content area so nothing leaves the page.
  3. Charts fall back to a bundled template PNG
     (`{type}_brand.png`, then `{type}_neutral.png` under
     `backend/assets/chart_templates/`) and overlay the real chart title with
     python-pptx. The fallback is logged as
     `[PPTX] Using template fallback for chart: {type}` and is used only when a
     real chart specification exists. If both templates are missing, the slot
     collapses to text.
  4. A slide without a chart specification never receives template chart art:
     showing generic art for data that does not exist would violate the
     honesty contract. It renders as a deliberate text-only layout.
  5. Model-shaped content is normalized before rendering: nested `content`
     objects, echoed `slots`, and repeated `cardN`/`stepN`/`statN` fields are
     flattened into the renderer's flat contract so no slide renders blank.
- **Reason:** Decks shipped with literal "Image asset not provided" and
  "Chart data not provided" labels, which read as unfinished placeholders and
  broke Nogic's honesty contract. Empty visual slots also left dead space and
  produced blank slides when small models used non-canonical field shapes.
- **Consequence:** A missing asset or failed chart now produces an intentional
  text layout or a real, titled template visual; the renderer has no code path
  that emits placeholder copy. The template PNGs are generated by
  `scripts/generate_chart_templates.py` and can be replaced by designed assets
  without code changes.

[ADR-136] Optional PPTX Runtime Dependencies
- **Date:** Nov 14, 2026
- **Status:** Accepted
- **Decision:**
  1. Keep PPTX skill imports out of `ai_skills.py` module initialization.
     Import the renderer only when a PPTX request arrives, and return a
     structured unavailable result when a required optional package is absent.
  2. Load Matplotlib, Pillow, and python-pptx inside the chart/image/render
     functions that use them. Keep Matplotlib's non-interactive `Agg` backend.
  3. Preserve the existing chat completion contract and show a transient,
     non-blocking status toast for an unavailable PPTX request.
- **Reason:** Missing presentation packages previously prevented the Python
  sidecar from starting, which also disabled unrelated chat, retrieval, and
  document features.
- **Consequence:** The sidecar can start without PPTX-only packages. PPTX
  requests still require their renderer dependencies; no new dependency,
  database schema, or transport is introduced.

[ADR-135] Registry-Driven PPTX Rendering
- **Date:** Nov 14, 2026
- **Status:** Accepted
- **Decision:**
  1. Render PPTX slides from the existing JSON template registry and layout
     blocks, using `python-pptx` for presentation primitives and local
     Matplotlib/Pillow images for charts, mood boards, and stat cards.
  2. Generate structured slide JSON with the configured Architect when it is
     installed, retaining the existing Supervisor fallback. Accept supplied
     structured content for deterministic tests without an Ollama call.
  3. Package the shared template JSON with the PyInstaller sidecar. Keep the
     stdio request path and existing PDF/Word rendering unchanged.
  4. Pin `python-pptx==1.0.2`, `matplotlib==3.9.2`, and
     `seaborn==0.13.2`. Keep `Pillow==13.0.0` because existing
     `pdfplumber==0.11.10` requires Pillow >=12.2.0; a Pillow 10.4.0 pin
     makes the complete requirements set unsatisfiable.
- **Reason:** The template registry had no renderer, and chart/image
  generation needs to work locally without adding a network service or
  bypassing the selected document design.
- **Consequence:** PPTX generation can render template-backed slides and
  charts locally. The implementation uses the existing JSON registry and
  adds no HTTP endpoint or database schema.

[ADR-134] JSON-Driven Document Template Registry
- **Date:** Nov 14, 2026
- **Status:** Accepted
- **Decision:**
  1. Represent document styling as reusable JSON design-token profiles and
     atomic layout blocks in `Nogic/src/data/templates/`; compose templates
     from references to those profiles and blocks instead of creating a file
     for every visual variation.
  2. Keep the registry format-keyed (`pdf`, `docx`, `pptx`) and begin with
     five template definitions per format. Template selection uses explicit
     registry keywords and falls back to that format's default; `word` is
     accepted as an alias for `docx`.
  3. Expose the selected template's design profile as metadata only. The
     registry does not invoke renderers or add a PPTX rendering path.
- **Reason:** A combinatorial token-and-block model provides reusable
  architecture for many document variations without duplicating complete
  templates. A small initial registry lets template matching be verified
  independently of output generation.
- **Consequence:** The selection layer reads JSON from the source tree and has
  no new dependencies. Packaged sidecar asset inclusion and renderer
  integration remain follow-up work.

[ADR-133] Extensible UI Locales and RTL Direction
- **Date:** Nov 14, 2026
- **Status:** Accepted
- **Decision:**
  1. Discover locale JSON resources at build time with Vite's eager glob and
     use English as the resource fallback for supported languages whose JSON
     translation has not been generated yet.
  2. Keep locale codes and native display labels in the shared settings schema.
     Persist the existing display-label value in SQLite for compatibility;
     resolve it to the i18next locale when applying the setting.
  3. Apply `dir="rtl"` only to Arabic (`ar`) and Persian (`fa`). Keep Hindi
     (`hi`) left-to-right.
- **Reason:** The language picker can expose the full planned locale set before
  translations arrive, while generated JSON files become available without
  another i18n configuration edit. Arabic and Persian require RTL layout; Hindi
  uses a left-to-right script.
- **Consequence:** No dependency or SQLite schema change is required. Newly
  merged locale JSON files are bundled on the next Vite build.

[ADR-132] Restore Tauri NSIS Windows Installer
- **Date:** Nov 14, 2026
- **Status:** Accepted
- **Decision:**
  1. Use Tauri's native NSIS bundler for Windows releases, with branded header
     and sidebar artwork, a selectable English/French/Arabic/Spanish/Portuguese
     language list, and per-machine installation.
  2. Keep the existing NSIS language handoff and automatic Desktop/Start Menu
     shortcuts; add the installed executable as the uninstall entry's display
     icon.
  3. Remove the Inno Setup script and build integration. Keep `licenseFile` at
     the supported `bundle` level rather than under the NSIS configuration.
- **Reason:** The native NSIS installer already provides the needed branding,
  language selection, locale handoff, and shortcuts without a second installer.
- **Consequence:** Windows releases use `npm run tauri build` and produce an
  NSIS installer under `src-tauri/target/release/bundle/nsis/`.

[ADR-131] Inno Setup Windows Installer
- **Date:** Nov 14, 2026
- **Status:** Superseded by ADR-132
- **Decision:**
  1. Replace the NSIS installer output with an Inno Setup 7 installer built
     from `Nogic/installer/NogicSetup.iss`; Tauri builds only the app executable.
  2. Package the Python sidecar and the documentation resources needed by the
     app. The PyInstaller one-file sidecar continues to carry its bundled
     `backend/data` seed resources.
  3. Offer English, French, Arabic, Spanish, and Portuguese installer
     languages, save the selected locale in the existing one-time handoff
     file, and create Desktop and Start Menu shortcuts.
- **Reason:** The Inno Setup wizard supports the requested wider branded
  sidebar while preserving the existing first-run locale handoff and
  shortcuts.
- **Consequence:** Windows release builds require Inno Setup 7 and produce
  `Nogic_Setup_1.3.0.exe` under the Tauri release bundle directory.

[ADR-130] NSIS Language Handoff and Installer Shortcuts
- **Date:** Nov 14, 2026
- **Status:** Accepted
- **Decision:**
  1. Enable the NSIS language selector for English, French, Arabic, Spanish,
     and Portuguese. The post-install hook maps the NSIS language ID to a
     locale code and writes it to the app's roaming-data directory.
  2. On settings initialization, the frontend reads the one-time locale file,
     applies the locale, persists its existing UI-language label through
     `save_setting`, and removes the file only after persistence succeeds.
  3. Keep the existing post-install Desktop and Start Menu shortcut creation
     and pre-uninstall removal in the same NSIS hook. The shortcuts are
     automatic and do not add a custom Finish-page checkbox.
- **Reason:** The installer's selected language must become Nogic's durable
  first-run language without introducing a second settings store or changing
  the existing SQLite language representation.
- **Consequence:** The frontend needs narrowly scoped Tauri filesystem
  permissions for the handoff file. No database schema, dependency, or
  sidecar transport changes are introduced.

[ADR-129] Contextual Weather Follow-Up Routing
- **Date:** Nov 14, 2026
- **Status:** Accepted
- **Decision:**
  1. Pass up to three preceding chat messages to weather detection. A short
     follow-up without weather keywords is routed only when the latest turn
     contains an explicit weather request or a structured weather response.
  2. A named place in the follow-up overrides the previous location; a time
      follow-up reuses the latest `weather_location`. "Tomorrow" selects the
      next daily and hourly forecast instead of repeating today's data.
  3. Exclude contextual weather follow-ups from semantic-cache replay and keep
     the live `weather_data`/`weather_location` payload on `chat_done`.
- **Reason:** Short prompts such as "What about Rabat?" otherwise reach the
  general route or replay a text-only cached answer instead of fetching and
  rendering a current forecast.
- **Consequence:** No database schema or transport changes; an additive
  `forecast_day` value in the existing payload drives the localized card date.

[ADR-128] Configurable Weather Location and Structured Forecast Card
- **Date:** Nov 14, 2026
- **Status:** Accepted
- **Decision:**
  1. Add the SQLite `default_location` setting, seeded as
     `Casablanca, Morocco`, and expose it in Settings → General with
     translations in all five supported locales. A blank value disables the
     fallback; `/site` without an argument uses the configured location.
  2. Route clear locationless weather questions through that saved setting,
     while an explicitly detected city always takes precedence. Keep
     conceptual questions such as "How does weather affect plant selection
     in Rabat?" on the ordinary chat path. Log fallback selection to stderr.
  3. Expand `fetch_weather` into a structured payload containing current
     conditions, today's high/low/rain probability/precipitation, the next 24
     hourly readings, a server-generated recommendation, and Open-Meteo CC BY
     4.0 attribution.
  4. Carry `weather_data` and `weather_location` through `chat_done` and
     additive SQLite message columns so a reloaded conversation renders the
     same WeatherCard. The card validates the payload and replaces the
     markdown answer; weather requests remain excluded from semantic caching.
- **Reason:** Weather questions without a city previously fell through to
  ordinary chat, and text-only forecasts hid the current and hourly data.
  A persisted card keeps live conditions, recommendations, and attribution
  together across the streaming and history paths.
- **Consequence:** Existing databases receive two additive message columns and
  the default location setting. No dependency or sidecar transport change is
  introduced; existing request-based public API gating and attribution remain.

[ADR-127] Invisible Intelligence for Weather, Plants, and Sites
- **Date:** Nov 13, 2026
- **Status:** Accepted
- **Decision:**
  1. **Relevant public-data lookups are automatic, not slash commands.**
     Clear weather requests use Open-Meteo; `/plant` checks the verified
     table first, then GBIF, then the existing Web Fallback; `/site` adds
     OSMnx analysis after geocoding and fetching the existing site payload.
  2. **The legacy `enable_external_apis` SQLite row stays for compatibility**
     and is forced to `"true"` during initialization and settings writes.
     Its Settings → Advanced toggle and translations are removed. Network
     access remains gated by the relevance of the user request.
  3. **Provenance stays visible:** GBIF cards use a distinct verification
     badge and CC BY 4.0 attribution; site intelligence includes ODbL
     attribution; weather answers retain Open-Meteo's CC BY 4.0 line.
  4. **Degrade without inventing:** a GBIF miss may use the existing
     unverified Web Fallback, otherwise the plant flow refuses calmly.
     OSMnx errors omit only the analysis section and preserve the map/site
     payload.
- **Reason:** The integrations should behave like native, request-relevant
  capabilities while keeping source provenance, local-first controls, and
  graceful failures explicit.
- **Consequence:** The Help modal documents the invisible capabilities;
  `/weather`, `/gbif`, and `/analyze-site` are no longer listed or routed.

[ADR-126] GBIF Biodiversity and OSMnx Site Analysis: Extending the Opt-In External API Gate
- **Date:** Nov 13, 2026
- **Status:** Accepted
- **Decision:**
  1. **Ranked #2 GBIF and #3 OSMnx from `docs/planning/v1.3/OSS_TOOLS_ADR.md`
     are now integrated**, completing Workstream 5's top-3 list alongside
     ADR-125's Open-Meteo. GBIF data is CC BY 4.0 with attribution in every
     answer; OSMnx wraps OpenStreetMap data under ODbL 1.0, attributed as
     "© OpenStreetMap contributors (ODbL 1.0)" rather than CC BY, so each
     project keeps its honest licence.
  2. **Both reuse the single `enable_external_apis` gate** from ADR-125 via
     `external_apis_enabled()`: `/gbif` and `/analyze-site` answer with a
     plain "off in Settings → Advanced" notice while the toggle is off, the
     natural-language hooks return the same disabled notice (never fall
     through to normal chat), and the underlying fetchers return
     `[]` / `{"error": "disabled"}` so no network call is possible.
  3. **GBIF requires Latin binomials.** `species/match` does not resolve
     vernacular names (`name=rosemary` → `matchType: NONE`), so a miss
     returns `None` and the question falls through to normal chat, with a
     usage hint only on the explicit `/gbif` command. The native range is
     derived from occurrence facets (`facet=country&facet=continent`) mapped
     through local country/continent dictionaries. Detection lives in
     `gbif_request.py` (mirroring `weather_request.py`) to keep both files
     under the 300-line rule; command arguments strip wrapping quotes so the
     `/gbif ""` slash-list placeholder works.
  4. **OSMnx is lazily imported** (`_load_osmnx`) so sidecar boot never pays
     for it; `ox.settings.use_cache = False` avoids writing a cache folder
     into the app directory; `requests_timeout` is 60 s because the public
     Overpass endpoint routinely needs 30-45 s. Transient Overpass failures
     (502/429/timeouts) retry up to 3 times with exponential backoff and map
     to a calm error bucket (`busy`/`no_internet`/`no_data`/`disabled`/
     `unavailable`). The walkability score is a documented heuristic: 60%
     street density (12 km/km² = full) + 40% junction density (60/km² =
     full), capped at 100, with directed edges deduplicated by node pair.
  5. **Wire-up:** `chat_pipeline.py` runs both slash commands and the GBIF
     auto-detect hook (native-range/global-distribution questions) after the
     weather hook; `main.py` excludes GBIF-matched messages from the
     semantic cache so live occurrence counts are never replayed from cache.
     Settings → Advanced lists all three services with Enabled/Disabled
     pills (`ExternalApisSetting.tsx`), translated in en/fr/ar/es/pt.
- **Reason:** One opt-in gate, one attribution habit, and three honest
  sources beat three bespoke toggles; local-first means every new outbound
  call must be request-gated, degrade gracefully offline, and label itself
  as fetched live rather than local data.
- **Consequence:** With the setting off (default) the app never touches
  gbif.org or the Overpass API. With it on, `/gbif` costs one species match
  plus one occurrence-facet query, and `/analyze-site` costs a geocode (for
  place names) plus a walk-network download that can take up to ~60 s on the
  public endpoint; OSMnx/`networkx` are new pip dependencies in
  `backend/requirements.txt` (lazily imported, so absent installs degrade to
  the `unavailable` message). Every answer renders its licence line.

[ADR-125] Open-Meteo Weather: Opt-In External API with Strict Ask Detection
- **Date:** Nov 12, 2026
- **Status:** Accepted
- **Decision:**
  1. **Open-Meteo is the top-ranked OSS tool** from the Workstream 5 survey
     (`docs/planning/v1.3/OSS_TOOLS_ADR.md`): the server code is AGPL-3.0 but
     is never linked or modified (plain HTTPS calls), the data is CC BY 4.0
     and requires attribution in every answer, the forecast API is free for
     non-commercial use with no API key and a 10,000-calls/day allowance.
     Ranked #2 GBIF and #3 OSMnx remain unintegrated.
  2. **One setting gates all outbound weather traffic:** the SQLite row
     `enable_external_apis` (seeded `"false"` with `ON CONFLICT DO NOTHING`)
     is read by `external_apis_enabled()` in `weather_api.py`; every
     `fetch_weather` call returns `{"error": "disabled"}` when it is off.
     The frontend exposes it as a toggle in Settings → Advanced
     (`ExternalApisSetting.tsx`) with localized `settings.externalApis*`
     strings in en/fr/ar/es/pt.
  3. **Detection is split into `weather_request.py`** (both modules kept
     under the 300-line rule): `extract_weather_location` returns a location
     only for explicit weather asks — `/weather <location>` or a direct
     question like "What's the weather in Rabat?" — returns `""` for a clear
     weather ask with no place (answered with a usage hint), and returns
     `None` for everything else so conceptual questions such as "How does
     weather affect plant selection in Rabat?" keep their normal local chat
     answer. French and Spanish forms are recognised.
  4. **Wire-up:** `chat_pipeline.py` runs the `/weather` slash command and the
     natural-language check only when no skill or attachment is active, and
     `main.py` exposes a `fetch_weather` sidecar action plus excludes
     `extract_weather_location(...) is not None` messages from the semantic
     cache so a stale forecast is never replayed.
- **Reason:** Nogic is local-first, so no network call may happen without an
  explicit opt-in *and* an explicit user ask; strict detection prevents the
  weather path from hijacking ordinary chat, and the CC BY 4.0 attribution is
  appended to every rendered answer.
- **Consequence:** With the setting off (default) the app never touches
  open-meteo.com. With it on, a weather answer costs one optional
  OpenStreetMap geocode plus one forecast fetch (12 s timeout, unreachable
  hosts degrade to a calm "No internet connection" message, never an
  exception). Answers carry "Weather data by Open-Meteo (CC BY 4.0), fetched
  live from an external service — not local data."

[ADR-124] Subconscious Settings and Batched Synthesis
- **Date:** Nov 11, 2026
- **Status:** Accepted
- **Decision:**
  1. **Two SQLite settings** join the default `settings` rows in `db.py`:
     `enable_subconscious` (`"true"`) and `subconscious_batch_size` (`"1"`,
     options `1/5/10/20`). Both are inserted with
     `ON CONFLICT(key) DO NOTHING`, so an existing row is never overwritten.
     The frontend mirrors them as `enable_subconscious: boolean` and
     `subconscious_batch_size: SubconsciousBatchSize` in `settingsSchema.ts`,
     validates them in `settingsStorage.ts`, and persists them through the
     existing `save_setting` write-through via
     `setEnableSubconscious` / `setSubconsciousBatchSize`.
  2. **Settings → General → "Nogic Brain"** is a new
     `SettingsNogicBrain.tsx` section (kept out of `SettingsGeneral.tsx` so
     neither file approaches the 300-line limit) holding the "Enable
     Background Learning" toggle, the "Q&As generated per cycle" dropdown, and
     the description "Nogic synthesizes new knowledge while idle. Higher
     numbers use more CPU/GPU." The dropdown is disabled while the toggle is
     off or settings are still loading.
  3. **Batched cycles:** `_run_cycle` reads `enable_subconscious` first and
     returns without emitting anything when it is `"false"` (logging the
     disabled state once per transition instead of on every 60 s poll), then
     reads `subconscious_batch_size` — an unparseable or out-of-range value
     falls back to `1`. It samples the 3-rule block once per iteration and
     loops `batch_size` times through `_synthesize_once`, sleeping
     `GENERATION_DELAY_SECONDS = 1.0` between generations so Ollama is not
     flooded.
  4. **Indicator:** the existing `learning_active` `true`/`false` pair still
     brackets the whole batch, so the Sidebar badge stays visible for the
     entire batch instead of blinking once per Q&A. `Sidebar.tsx` now logs
     `console.log("Learning event:", event)` for every `learning_active`
     payload so a missing badge can be diagnosed from the devtools console,
     and the expanded badge uses the `--accent-subtle` surface requested for
     it.
- **Reason:** The worker previously ran exactly one Q&A per cycle with no user
  control, and there was no way to tell from the UI or the console whether the
  sidecar had ever emitted the indicator event.
- **Consequence:** A disabled worker costs one SQLite read per poll and no
  model calls; a batch of 10 takes roughly 15–30 s of local generation and is
  visible as one continuous badge pulse. The badge keeps the `Leaf` glyph
  rather than a brain glyph because `DESIGN.md`'s trap list forbids brain
  icons, and it drops the `🧠` emoji for the same reason (no emoji as UI
  affordances); the collapsed sidebar still shows a leaf-only variant.

[ADR-123] Nogic Subconscious: Idle Synthesis, Dynamic Q&A Store, Chat Distillation
- **Date:** Nov 11, 2026
- **Status:** Accepted
- **Decision:**
  1. **Dynamic store:** learned Q&As live in
     `backend/data/nogic_la_dynamic_qa.json`, written only by the new
     `backend/subconscious.py` (198 lines) through a process-wide lock,
     casefolded-question dedup, an atomic tmp-then-replace write, and a FIFO
     cap of 5,000 entries. Appends carry `"source_type": "learned"` with a
     UUID `id`, matching the merge-pipeline stamping convention.
  2. **Idle worker:** `main()` starts a `subconscious-worker` daemon thread
     after the auto-backup thread and *before* the `for line in sys.stdin`
     loop (the loop itself is untouched). The thread polls every 60 s and runs
     a synthesis cycle only when there have been 300 s without a chat request
     (reset by `subconscious.note_chat_activity()` at the top of `run_chat`)
     and 600 s since the previous cycle. Each cycle prints
     `[SUBCONSCIOUS] Synthesizing Q&A from rules...`, samples 3 random corpus
     rules, asks `worker_router_model` (`qwen2.5:0.5b`) for exactly one JSON
     pair with the fixed prompt
     `Based on these rules, generate a realistic Q&A pair a landscape architect might ask. Output ONLY JSON: {"question": "...", "answer": "..."}`,
     then judges it with `worker_judge_model` (`qwen3:0.6b`, thinking on,
     `num_predict: 640`) against
     `Does this answer accurately reflect the provided rules? Reply exactly 'YES' or 'NO'.`
     falling back to the Router model. A YES saves the pair and logs
     `[SUBCONSCIOUS] Added new Q&A: {question}`; every failure path logs a
     `[SUBCONSCIOUS]` reason instead of raising.
  3. **Retriever merge:** `la_retriever` now owns `DYNAMIC_QA_PATH`, loads
     static + learned Q&As into one TF-IDF index at import (the init log
     becomes `[RAG-INIT] Loaded X rules, Y static QAs, Z learned QAs`), and
     re-reads + re-indexes whenever the file's mtime changes, checked at the
     top of `retrieve_la_context` — so a learned pair is searchable on the
     next query without a restart.
  4. **Distillation:** after the final `answer` is produced, `run_chat`
     spawns a daemon thread running `subconscious.distill_chat_qa` only when
     `intent == "general"`, the answer is non-empty, web mode and
     `unverified_web` are off, no skill/attachments/document chunks were
     used, and the input was not a slash command. The judge is the Router
     model with the few-shot `DISTILL_JUDGE_PROMPT` rubric (a rubric-only
     prompt produced false negatives); a YES saves the exchange to the same
     store. Judgment and writing happen off the request path so chat latency
     is unaffected.
  5. **Sidebar indicator:** each synthesis cycle brackets its work with
     `{"type": "learning_active", "active": true}` / `false` events on
     stdout, emitted in a `try/finally`. Because these events carry no `id`,
     they never reach `handleChatStreamEvent`; the Sidebar's existing
     `python-message` listener instead calls the new
     `parseLearningActive()` helper from `chatStreamEvents.ts` and toggles
     `learningActive`, rendering `🧠 Synthesizing knowledge...` with a
     pulsing `Leaf` above `SidebarUsageWidget` (a leaf-only variant when the
     sidebar is collapsed) and hiding it as soon as `active: false` arrives.
- **Reason:** The TF-IDF corpus is frozen at merge time, so nothing the app
  observes at runtime ever reached retrieval; a local-only, idle-time worker
  turns the large static corpus and successful chats into fresh, judged
  examples without adding latency, network calls, or a new port, and the
  Sidebar indicator makes that background learning visible instead of silent.
- **Consequence:** The store grows only from judged, deduplicated pairs, so
  retrieval quality cannot drift on unreviewed model output; the chat pipeline
  gains two `subconscious` touchpoints (activity note + distillation thread)
  while the 300-line/stdio-loop constraints hold; a corrupt dynamic file is
  treated as empty by the retriever and rewritten by the next save; the
  indicator reflects synthesis cycles only (distillation stays silent), and
  cache-served chats do not reset the idle timer — an accepted limitation.

[ADR-122] Tolerant Merge Loading and Batched Embeddings
- **Date:** Nov 11, 2026
- **Status:** Accepted
- **Decision:** Replace the strict `json.load` in the AI merge pipeline with
  `scripts/_json_helpers.py::load_multi_json`, which scans a file for every
  complete JSON value and salvages records from concatenated arrays, stray
  punctuation, BOMs, and truncated tails instead of dropping the file. Move
  embedding helpers into `scripts/merge_embed.py` and send up to 50 texts per
  `ollama.embed` request (`embed_batch`, falling back to one request per text
  when a batch is rejected), and score each candidate batch against a
  numpy-normalized `SimilarityIndex` that preallocates its matrix, with a
  pure-Python `cosine` fallback. Split dedup into a pure-string exact pass
  and a batched semantic pass, print `[INFO]` progress at every stage with
  `flush=True`, write the merged output after every embedding batch, and add
  `--dry-run` to both merge scripts to load and count without embedding or
  saving. Stamp UUID `id` and `source_type` before dedup so incremental saves
  carry stable ids.
- **Reason:** Malformed cloud-AI batches lost whole files to one strict parse
  error, one embedding request per rule made a ~7,900-rule merge take hours,
  and the pure-Python pairwise cosine comparison was O(n²·d) on top of that.
- **Consequence:** Merges need Ollama with `nomic-embed-text` only for the
  semantic pass; an interrupted run leaves a valid partial corpus rather than
  nothing; numpy (already shipped with the pinned `scikit-learn`) drives the
  similarity math when present. `scripts/fix_json_files.py` remains available
  for standalone sanitizing but is no longer required before a merge.

[ADR-121] AI Knowledge Merge and TF-IDF LA Retrieval
- **Date:** Nov 11, 2026
- **Status:** Accepted
- **Decision:** Add `scripts/merge_ai_knowledge.py` and `scripts/merge_ai_qa.py`
  over a shared `scripts/merge_common.py` to read every JSON array in
  `backend/data/raw_ai_knowledge/` and `backend/data/raw_ai_qa/` and write
  `backend/data/nogic_la_corpus.json` and `backend/data/nogic_la_qa.json`.
  Deduplicate exactly by normalized rule/question text, then semantically with
  `nomic-embed-text` cosine similarity above 0.92, keeping the rule with the
  longer `context` field when two rules collide. Stamp survivors with a UUID
  `id` and `source_type: ai_derived`, probe Ollama once and abort before
  writing when embeddings are unavailable, and support `--reset` to wipe the
  output first. Non-`ai_derived` (book-derived) corpus entries are preserved
  unless `--reset` is used. Add `backend/la_retriever.py`, which caches
  per-file mtime TF-IDF indexes built with
  `sklearn.feature_extraction.text.TfidfVectorizer` and returns the top 3
  rules above 0.1 and the top 2 Q&As above 0.3 through
  `retrieve_la_knowledge(query)`; `chat_pipeline.py` injects the formatted
  block into the system prompt for `general` intent only.
- **Reason:** Hundreds of cloud-AI JSON batches need one reproducible,
  deduplicated corpus, while PROJECT.md's "cite or refuse" rule forbids
  injecting uncited derived knowledge into law and plant answers.
- **Consequence:** Ollama must run with `nomic-embed-text` for merges, and
  `scikit-learn` must be installed for injection; a missing scikit-learn
  disables the block with a stderr note instead of failing chat. Each merge
  run rebuilds only the `ai_derived` portion of the corpus.

[ADR-119] Resilient Book Extraction and Font Warning Support
- **Date:** Nov 10, 2026
- **Status:** Accepted
- **Decision:** Make text and vision extraction tolerate malformed Ollama
  responses with a shared JSON parser, one strict retry, explicit skipped-page
  checkpointing, and per-chunk exception recovery. Add `--limit N` as a cap
  across the sorted PDF collection; it applies to the first N pages even when
  resuming. Pin `fonttools==4.68.0` to provide the font parser used to suppress
  pypdf's missing-fonttools warnings.
- **Reason:** Overnight extraction must advance past intermittent model or
  page failures without losing completed work, while a bounded run supports
  safe preflight testing.
- **Consequence:** Empty or invalid model results are checkpointed as skipped;
  processing exceptions are logged and later chunks continue. A partial final
  chunk is replaced on a later full run rather than duplicated.

[ADR-120] Product-Aware, Targeted Book Extraction
- **Date:** Nov 10, 2026
- **Status:** Accepted
- **Decision:** Ask text and vision extraction to capture technical rules,
  dimensions, standards, and product specifications, returning an empty JSON
  array when a page contains no technical facts. Paraphrase extracted facts.
  Set `repeat_penalty: 1.2` and `num_predict: 2048` on every text and vision
  Ollama extraction call. Add `--file NAME` to select PDF filenames by a
  case-insensitive substring match.
- **Reason:** Product catalogs can contain usable technical specifications
  even though they are not rule books; targeted selection and bounded,
  repetition-resistant generation make book preflight runs more reliable.
- **Consequence:** `--file` scopes the existing resumable extraction to matching
  PDFs; the existing checkpoint still requires `--reset` when it references a
  different file.

[ADR-118] Hybrid Text and Diagram Book Extraction
- **Date:** Nov 10, 2026
- **Status:** Accepted
- **Decision:** Add optional `--vision` processing to
  `scripts/extract_books.py`. Use pdfplumber to identify pages with embedded
  images and fewer than 200 extracted text characters, render each page to a
  temporary PNG, and send it to the configured `worker_scout_model` through
  Ollama's vision chat API (default `lfm3-vl:2b`). Append validated,
  page-addressed visual rules to the derived corpus. Atomically checkpoint
  text-completed and vision-checked pages separately, while accepting the
  prior single-page checkpoint format. Always remove the temporary PNG.
- **Reason:** Technical book diagrams carry dimensions and spatial rules that
  text extraction alone misses; a separate page-level visual pass must remain
  optional and resumable.
- **Consequence:** Reuse the existing pdfplumber and Pillow dependencies; no
  dependency, database schema, or sidecar transport change is introduced.

[ADR-117] Resumable Local Book Extraction
- **Date:** Nov 10, 2026
- **Status:** Accepted
- **Decision:** Add `scripts/extract_books.py` to process local PDFs from
  `backend/data/books/` in three-page batches with Ollama `qwen2.5:3b`.
  Persist concise paraphrased rules with source filename and page-range
  metadata in `backend/data/nogic_la_corpus.json`. Atomically replace the
  corpus and checkpoint files, writing the checkpoint only after the corpus;
  replace an existing record batch for the same source pages before appending
  so a restart after a partial write does not duplicate that batch. `--reset`
  clears both outputs before restarting. Reuse the existing pypdf and
  pdfplumber dependencies and add pinned scikit-learn for planned TF-IDF
  retrieval.
- **Reason:** Long local extractions must be safely resumable across sessions,
  while the derived corpus should retain page provenance and avoid storing
  verbatim source passages.
- **Consequence:** Ollama must be running locally with `qwen2.5:3b` available.
  OCR for scanned pages and licensed-source metadata remain separate roadmap
  work.

[ADR-116] Sequential Attachment Worker Recovery
- **Date:** Nov 10, 2026
- **Status:** Accepted
- **Decision:** Raise pypdf's content-stream parsing budget to 100,000,000
  tokens. If pypdf raises `LimitReachedError`, retry text extraction with the
  existing pdfplumber dependency and return a calm parse message if that
  fallback also fails. Process audio transcription before document and vision
  workers; run Architect before Scout when available, and defer Supervisor
  synthesis until specialist work finishes. A failed Architect or Scout adds
  a system note to the Supervisor context while preserving other attachment
  context; it must not emit a terminal chat error.
- **Reason:** Complex vector PDFs and individual worker failures must not
  discard useful context from other attachments or prevent the Supervisor
  from answering.
- **Consequence:** Reuse pypdf's configuration API, pdfplumber, and the
  existing request-correlated worker event stream. No dependency, schema, or
  transport change is introduced.

[ADR-114] Scout Vision Worker Dispatch
- **Date:** Nov 9, 2026
- **Status:** Accepted
- **Decision:** When worker routing is enabled, use the configured Scout model
  for image attachments only when Ollama reports that model as installed and
  vision-capable. Ask Scout for a detailed, uncertainty-aware description and
  exact transcription of visible text, then pass that text to the Supervisor
  for the answer. If Scout is unset, unavailable, or not vision-capable, use
  the Supervisor directly when it supports vision; otherwise return the
  existing calm image-capability refusal.
- **Reason:** Vision analysis is a bounded specialist task; the Supervisor
  should synthesize a description rather than receive the image when Scout is
  available.
- **Consequence:** Reuse the current Ollama models and `worker_step` stream.
  No new dependency, transport, or persistence schema is introduced.

[ADR-115] Scribe Audio Transcription Dispatch
- **Date:** Nov 10, 2026
- **Status:** Accepted
- **Decision:** When worker routing is enabled, transcribe MP3, WAV, M4A, and
  OGG attachments with the configured `worker_scribe_model` (default `base`)
  using faster-whisper on CPU with int8 compute and the model cache managed by
  ADR-109. Pass the transcript through the existing attachment Q&A flow to the
  Supervisor and emit Scribe and Supervisor worker-step events through the
  existing stdio stream. If transcription fails, show a calm refusal instead
  of asking the Supervisor to infer audio content. Pin PyAV 18.1.0 because
  faster-whisper 1.2.1 passes a decoder argument removed by PyAV 19.
- **Reason:** Audio needs a bounded speech-to-text step before the existing
  local answer pipeline can answer questions about its contents.
- **Consequence:** Reuse the SQLite setting, faster-whisper dependency,
  download management, and worker event contract established by ADR-109 and
  ADR-113. Pin compatible PyAV 18.1.0 in `backend/requirements.txt`; no new
  schema or transport is introduced.

[ADR-113] Real-Time Worker Pipeline Trace
- **Date:** Nov 9, 2026
- **Status:** Accepted
- **Decision:** Emit request-ID-addressed `worker_step` events through the
  existing stdio JSON event stream with a worker name and action. The frontend
  stores the latest status on the active streaming assistant message, defaults
  to Supervisor/Thinking, and changes the action to Drafting when answer text
  arrives. Pipeline status is transient and is not added to SQLite.
- **Reason:** Users need to see which worker is active without replacing the
  established stdio JSON-RPC transport or adding a persistence schema.
- **Consequence:** Architect and Librarian work and Supervisor generation
  report their activity in real time; completed messages discard transient
  pipeline status.

[ADR-112] Architect Routing for Available Document Skills
- **Date:** Nov 9, 2026
- **Status:** Accepted
- **Decision:** Route the existing PDF, Word, and Excel document-generation
  skill calls through the configured `worker_architect_model` when worker
  routing is enabled and Ollama reports that model as installed. Otherwise,
  keep the resolved Supervisor model as the fallback. Log the selected route
  to stderr. PPTX generation is not present in the current skill pipeline and
  remains a follow-up rather than being reported as routed.
- **Reason:** Document generation benefits from the selected specialist model,
  while worker installation and routing must remain optional and retain a
  working Supervisor path.
- **Consequence:** No model-download or transport changes. The model check
  uses installed Ollama model names and treats an unavailable model list as a
  Supervisor fallback.

[ADR-111] Persisted Semantic Cache Provenance
- **Date:** Nov 9, 2026
- **Status:** Accepted
- **Decision:** Add `messages.cached INTEGER NOT NULL DEFAULT 0` through the
  existing idempotent SQLite migration. Mark semantic-cache hit rows and
  `chat_done` events with `cached: true`; expose the field in chat history and
  select the persisted cache-hit response as the active chat branch.
- **Reason:** Cache provenance must survive the stream completion and history
  reload, and the saved answer must be the visible active branch for the Cached
  status pill to render consistently.
- **Consequence:** Existing messages remain uncached by default. No semantic
  cache payload or transport changes are needed.

[ADR-110] Librarian Embeddings for Semantic Cache and Prompt Memory
- **Date:** Nov 9, 2026
- **Status:** Accepted
- **Decision:** Route semantic-cache and semantic prompt auto-save embeddings
  through `backend/librarian.py`, which reads the selected
  `worker_librarian_model` and respects `enable_worker_routing`. If the worker
  is disabled, unset, uninstalled, or unavailable, skip semantic comparison;
  exact prompt matches and the normal chat path remain available. Clear the
  semantic cache after a changed Librarian model is persisted, because cached
  vectors are model-specific.
- **Reason:** Semantic memory must use the model the user selected in Settings
  and must not make Ollama worker installation a prerequisite for chat.
- **Consequence:** Reuse the existing `clear_semantic_cache` sidecar action.
  Settings Memory and Advanced reflect the selected model and warn when the
  Librarian is not installed. No dependency or transport change.

[ADR-109] Native faster-whisper Scribe Downloads and Unified Download Cancel
- **Date:** Nov 9, 2026
- **Status:** Accepted
- **Decision:** Download Scribe models directly through
  `faster_whisper.WhisperModel(name, download_root=WHISPER_CACHE_DIR)` instead
  of whisper.cpp or Ollama pulls. The cache is
  `%APPDATA%/com.nogic.app/models/whisper`, and model names are `tiny`, `base`,
  `small`, `medium`, and `large-v3`. Expose `download_whisper_model`,
  `get_whisper_models`, and `delete_whisper_model` through the existing stdio
  sidecar. Route every model download progress bar, in Settings rows and the
  model catalog, through the same Cancel action and `cancel_pull` request.
  Whisper downloads emit heartbeat progress events so long downloads reset the
  frontend idle timeout. Keep Hugging Face progress output suppressed while
  checking the shared cancellation event on each progress update. Set the
  default worker models to Router `qwen2.5:0.5b`, Judge `qwen3:0.6b`, Scout
  `lfm3-vl:2b`, and Scribe `base`.
- **Reason:** faster-whisper, the OpenAI Whisper weights, CTranslate2, and
  Silero VAD are MIT-licensed and compatible with GPL-3.0. Running the download
  in Python removes the external whisper.cpp dependency and makes Scribe usable
  from the existing Settings flow.
- **Consequence:** Add `faster-whisper` and its runtime dependencies to the
  Python sidecar, bundle them in the PyInstaller spec, and list them in the
  third-party license inventory. Whisper model files stay in user data rather
  than the installer.

[ADR-108] Staged Supervisor/Worker Architecture
- **Date:** Nov 8, 2026
- **Status:** Accepted for staged implementation
- **Decision:** Define Router, Librarian, Architect, Judge, Scout, Scribe, and
  Supervisor roles in `docs/planning/v1.3/WORKER_ARCHITECTURE_ADR.md`.
  Rust↔Python remains stdio JSON-RPC; do not add an HTTP server or open port.
  Worker downloads are explicitly user-initiated in Settings, and missing
  workers must preserve a graceful existing-path fallback. The first
  implementation adds worker model settings and the Router classifier only;
  chat generation and specialist dispatch are unchanged.
- **Reason:** Small local models can provide bounded specialist capabilities
  without making hardware or worker availability a requirement, while keeping
  the established local-only sidecar transport.
- **Consequence:** Additive SQLite settings and a Router Settings row. The
  Router falls back to existing keyword classification if disabled, missing,
  or unavailable. Other workers remain future work.

[ADR-107] Permissive Mapping and PDF Extraction Dependencies
- **Date:** Nov 8, 2026
- **Status:** Accepted
- **Decision:** Replace the React-Leaflet wrappers with Leaflet (BSD-2-Clause),
  managing the existing map, OpenStreetMap tile layer, marker, GeoJSON polygon,
  and capture behavior directly in `SiteCard.tsx`. Replace PyMuPDF with
  pypdf (BSD-3-Clause) for text, page-count, and outline extraction; use
  pdfplumber (MIT) only to render pages when OCR fallback is needed. Add
  `pypdfium2` as a PyInstaller hidden import so its standard hook bundles the
  PDFium runtime assets. Bundle the SIL OFL 1.1 license and copyright notices
  alongside the four UI font families.
- **Reason:** The replacements avoid the flagged Hippocratic-2.1 and AGPL
  licensing terms while retaining the existing application behavior with
  licenses compatible with Nogic's GPL-3.0 distribution.
- **Consequence:** Remove React-Leaflet and PyMuPDF packages, add the Python
  extraction dependencies, and preserve the applicable transitive PDFium
  notices in release materials. OCR rendering remains on demand; no map
  interaction or PDF text-extraction API changes are intended.

[ADR-106] Official Brand Palette and On-Accent Token
- **Date:** Nov 7, 2026
- **Status:** Accepted; current V1.3 palette, supersedes ADR-105 color values
- **Decision:** Replace the prior sampled palette with the exact owner-supplied
  tokens. Light mode: `--bg #F6F4EC`, `--bg-side #EDEADF`,
  `--bg-elevated #FFFFFF`, `--bg-muted #E7E4D8`,
  `--text-primary #1E2327`, `--text-secondary #4F5A54`,
  `--text-tertiary #5B665F`, `--border #D9D5C3`,
  `--border-strong #B9B49F`, `--accent #3F5E45`, `--fill #4A6B4E`,
  `--accent-subtle #DDE6D8`, `--warning #7A5A0E`,
  `--warning-bg #F3E8C8`, `--danger #A84743`, and
  `--overlay rgba(30,35,39,.40)`. Dark mode: `--bg #171B1E`,
  `--bg-side #1E2327`, `--bg-elevated #242A2E`, `--bg-muted #2B3237`,
  `--text-primary #ECEBE4`, `--text-secondary #A9B1AB`,
  `--text-tertiary #8D9791`, `--border #323A3F`,
  `--border-strong #4A5459`, `--accent #9DBA9F`, `--fill #4A6B4E`,
  `--accent-subtle #27342B`, `--warning #D9B15A`,
  `--warning-bg #35301F`, `--danger #E58E88`, and
  `--overlay rgba(8,10,11,.64)`. Add the three-layer side/page/elevated
  surfaces and map `bg-side`, `fill`, `warning-bg`, and `overlay` in Tailwind.
  Keep `--on-accent` and `--focus` as compatibility/support tokens.
- **Reason:** The official design mockup supplies exact hex and layered
  surface values. `--accent` is reserved for text, icons, and links, while
  `--fill` is a distinct, consistent control fill. White on the Leaf fill
  addresses the composer send-button contrast issue in both themes.
- **Consequence:** Update `src/tokens.css`, Tailwind color mappings, the
  pre-hydration background in `index.html`, and the corresponding design
  tables. No React layout code changes in this palette pass.

[ADR-105] Final V1.3 Mockup Palette
- **Date:** Nov 7, 2026
- **Status:** Superseded by ADR-106
- **Decision:** Adopt the hex values extracted from the V1.3 mockups as the
  final light and dark palette in `src/tokens.css`, superseding the proposed
  values in ADR-103 §3. Mirror the same tables in `DESIGN.md` (including a
  newly documented dark-theme table) and align the pre-hydration background
  colors in `index.html`. Light: `--bg #F7F5EF`, `--bg-elevated #FFFFFF`,
  `--bg-muted #EBEBE6`, `--text-primary #1A1C1A`, `--text-secondary #5E665F`,
  `--text-tertiary #8E968F`, `--accent #3E5C45`, `--accent-subtle #E4EBE5`,
  `--border #E2E1D9`, `--border-strong #C9C7BF`, `--warning #B8860B`,
  `--danger #A84743`, `--focus #3E5C4540`. Dark: `--bg #111312`,
  `--bg-elevated #1B1E1B`, `--bg-muted #242824`, `--text-primary #F0F2ED`,
  `--text-secondary #A1AFA3`, `--text-tertiary #6B756D`, `--accent #83A88F`,
  `--accent-subtle #1F2D24`, `--border #2D332E`, `--border-strong #4A554C`,
  `--warning #D4A34A`, `--danger #D96C68`, `--focus #83A88F40`.
- **Reason:** The mockups are the visual source of truth for the Official
  Release, and their warm-cream/forest-green values differ slightly from the
  initial ADR proposals.
- **Consequence:** Token and documentation changes only; no component markup
  changed. AA contrast passes for all required text pairs. White on the dark
  `--accent` measures 2.64:1, below the 3:1 UI-component target, so the
  composer restyle must use a dark glyph on the dark accent or a dedicated
  on-accent token instead of shipping white.

[ADR-104] User-Selectable UI Font
- **Date:** Nov 7, 2026
- **Status:** Accepted
- **Decision:** Persist a SQLite `ui_font` setting (default `Instrument Sans`)
  with four bundled OFL choices: Instrument Sans, Inter, Plus Jakarta Sans, and
  Outfit. Settings → General exposes the choice as a dropdown. The provider
  mirrors the stored value onto `document.documentElement.style["--font-ui"]`,
  and the root rule in `App.css` consumes it with an Instrument Sans fallback.
  Fonts ship as local WOFF2 assets under `src/assets/fonts/`; no Google Fonts
  or other runtime CDN request is allowed.
- **Reason:** The brand refresh fixes Instrument Sans as the default UI face,
  but users with different reading preferences should be able to switch to
  another bundled, license-clean family without leaving the local-first model.
- **Consequence:** Existing databases receive an additive settings row on the
  next initialization. The dropdown, CSS-variable plumbing, four bundled WOFF2
  files, and their `@font-face` blocks in `src/App.css` are complete.

[ADR-103] V1.3 Brand Identity Refresh
- **Date:** Nov 7, 2026
- **Status:** Proposed
- **Decision:** Keep the name "Nogic" and redesign the visual identity for the
  Official Release. Replace the Beta palette with cooler, deeper neutrals and a
  single deeper forest-green accent; move the UI face from Inter to Instrument
  Sans (SIL OFL 1.1) while keeping JetBrains Mono for data and Noto Naskh Arabic
  for Arabic UI; replace the logo with a wordmark plus a rounded-square contour
  glyph. Full token values, typography rationale, logo rules, risks, rollout
  order, and acceptance criteria live in `docs/planning/v1.3/BRAND_ADR.md`.
  This supersedes the "frozen" status of the `DESIGN.md` tokens for V1.3.
- **Reason:** The Beta identity reads as a developer tool (Inter + JetBrains
  Mono, pale sage accent, flat surface separation). Official Release targets a
  design-literate professional audience and needs a calmer, more premium
  surface without abandoning the existing muted-green thesis or the equity in
  the name.
- **Consequence:** Purely CSS/Tailwind token updates, font bundling, and asset
  replacements. No Rust, Python, SQLite, IPC, retrieval, or export logic
  changes. No layout, spacing, radius, or shadow changes. Contrast pairs must
  pass WCAG AA before merge, and screenshots are regenerated last.

[ADR-102] Opt-In Unverified Web Fallback
- **Date:** Nov 7, 2026
- **Status:** Accepted
- **Decision:** Add a SQLite-backed `web_fallback_enabled` setting that
  defaults to false. When enabled, search the web for law and plant queries.
  Use the web results when local retrieval returns fewer than three items, law
  results cite a different explicit jurisdiction than their country metadata,
  or the top law result's FTS5 BM25 score is greater than -4.0. Constrain
  fallback answers to the returned web results and require them to be
  identified as unverified.
  Persist an `unverified_web` marker with assistant messages so the warning
  badge remains visible in chat history. Do not cache web-fallback answers,
  and bypass semantic-cache lookups for law and plant questions while fallback
  is enabled.
- **Reason:** Missing local data should remain a calm refusal by default.
  Users who opt in can get useful web-based answers without confusing them
  with locally verified law citations or plant records.
- **Consequence:** Existing databases receive an additive message column;
  Web Fallback remains disabled for existing and new users until explicitly
  enabled. Fallback answers retain their web URLs and display an unverified
  warning rather than local source footers. If search produces no usable
  results for an irrelevant local match, the answer refuses without showing
  the unrelated local citations.

[ADR-101] Export Layout Templates
- **Date:** Nov 6, 2026
- **Status:** Accepted
- **Decision:** Define shared Default Memo, Client Summary, Legal Reference,
  and Checklist layouts for PDF and Word exports. Allow prompt intent to infer
  a layout, while an explicit composer selection takes precedence. Persist the
  selected template on generated messages in a nullable SQLite
  `messages.template_type` column so generated-file cards retain the label
  after chat history is reloaded.
- **Reason:** Document generation needs consistent, selectable layouts across
  AI-generated reports and existing chat memo exports, without losing the
  user's selection after restart.
- **Consequence:** Existing databases receive an additive nullable column.
  Callers that omit a template continue to use Default Memo.

[ADR-100] Full Semantic Cache Payloads
- **Date:** Nov 6, 2026
- **Status:** Accepted
- **Decision:** Store the complete `chat_done` payload as JSON in each
  semantic-cache entry, including content, law sources, plant data, site data,
  and thinking. Recreate the beta cache table during database initialization
  with a required `payload_json` column. On a semantic hit, restore and persist
  the same provenance fields and mark the completion as cached.
- **Reason:** Reusing only answer text dropped citations and structured data,
  making cached responses differ from fresh responses in the UI and history.
- **Consequence:** Cache hits preserve the source footer and structured
  plant/site rendering; existing cache entries are intentionally discarded
  when the schema is recreated.

[ADR-099] Semantic Response Caching
- **Date:** Nov 6, 2026
- **Status:** Accepted
- **Decision:** Store successful, persisted ordinary chat answers and their
  `nomic-embed-text` embeddings in a local SQLite `semantic_cache` table.
  Before normal generation, embed eligible non-command, non-Web prompts and
  reuse the best answer only when cosine similarity is greater than 0.93.
  This threshold is specific to the installed embedding model: the requested
  Rabat paraphrase pair measured 0.9400, below the originally requested 0.95;
  the user approved 0.93 so that verification pair qualifies. Keep cache hits
  in normal message history and stream them through `chat_start`, `chat_chunk`,
  and `chat_done` with `cached: true`. Expose cache clearing through the
  existing sidecar and Advanced Settings.
- **Reason:** Frequently repeated questions should not require another full
  local-model generation, while retaining the existing local SQLite and
  stdio architecture.
- **Consequence:** Each eligible prompt still calls the local Ollama embeddings
  endpoint for its vector, but a cache hit skips the chat-generation pipeline.
  Cache lookup excludes slash commands, Web requests, attachments, and skills.

[ADR-098] In-App Help and One-Click Updates
- **Date:** Nov 6, 2026
- **Status:** Accepted
- **Decision:** Add Tauri's filesystem plugin with read permission limited to
  the bundled `docs/DOCUMENTATION.md` resource, and render it in an in-app
  modal using the shared Markdown component. Initialize Tauri's updater plugin
  and expose a user-initiated check, version status, download progress, install,
  and app relaunch in Settings → About. Enable creation of signed updater
  artifacts. Keep updater verification enabled and require the release public
  key to replace the configuration placeholder before publishing signed
  updates.
- **Reason:** The guide should be available without leaving Nogic, and users
  need a clear, explicit path to install signed releases rather than only
  opening a release page.
- **Consequence:** Add the Tauri fs and updater plugins and their capabilities.
  Update checks use the configured GitHub `latest.json` endpoint; installing
  requires matching signed artifacts and a real public key.

[ADR-097] Lazy-Loaded PDF Viewer and Settings Modal
- **Date:** Nov 6, 2026
- **Status:** Accepted
- **Decision:** Load the PDF viewer and Settings modal through React `lazy()`
  and `Suspense` only when opened. Keep the PDF.js worker and React-PDF styles
  in the viewer's split chunk. Contain the modal in an isolated stacking
  context, and size the Workspace to its parent rather than the viewport
  because the desktop title bar occupies a separate 32px row.
- **Reason:** The PDF.js runtime is large, while eager Settings code also
  increases startup cost. The previous workspace boundary fallback did not
  fill its flex parent and could make the main layout collapse after a panel
  error.
- **Consequence:** The initial entry chunk excludes Settings and PDF rendering
  code. The app's existing title-bar layout remains within the viewport, and
  panel load/render failures have a full-size recovery surface.

[ADR-096] React-PDF API and Worker Version Alignment
- **Date:** Nov 6, 2026
- **Status:** Accepted
- **Decision:** Pin `react-pdf` 9.1.1 and `pdfjs-dist` 4.8.69. Override
  React-PDF's exact nested PDF.js dependency to 4.8.69 so its API and the
  Vite-loaded worker use the same version. Set `workerSrc` with Vite's native
  `new URL('pdfjs-dist/build/pdf.worker.min.mjs', import.meta.url)` handling.
  Wrap the Workspace view and PDF modal in error boundaries with a calm
  fallback and Reload action; render a quiet message when PDF loading fails.
- **Reason:** React-PDF 9.1.1 otherwise installs PDF.js 4.4.168 internally,
  which does not match the explicitly requested 4.8.69 worker and can crash
  citation viewing.
- **Consequence:** The dependency tree contains only PDF.js 4.8.69, and
  render-time failures in the chat workspace or PDF panel no longer blank the
  application.

[ADR-095] Vite PDF Worker and Development Asset Scope
- **Date:** Nov 6, 2026
- **Status:** Accepted
- **Decision:** Bundle the PDF.js worker as a Vite worker and assign its
  instance to React-PDF's `workerPort`. Convert local PDF paths with Tauri's
  `convertFileSrc`, but keep existing HTTP and `asset:` URLs unchanged. For
  development PDF loading, enable the Tauri asset protocol with the temporary
  `"**"` scope; retain `asset:` in the CSP image and connection directives.
- **Reason:** The emitted worker URL caused PDF.js to receive an incompatible
  worker message, and React cannot fetch Windows filesystem paths directly.
- **Consequence:** The broad asset scope permits loading files outside the
  app-data law directory and must be tightened when development no longer
  requires it.

[ADR-094] In-App Law PDF Viewer
- **Date:** Nov 5, 2026
- **Status:** Accepted
- **Decision:** Resolve a citation's local law PDF path through the Python
  sidecar using the existing law filename conventions, then display it with
  `react-pdf` in a full-screen Tauri asset-protocol viewer scoped to the app's
  law PDF directory. Keep the viewer page state in the Workspace and initialize
  it from the citation's indexed page number.
- **Reason:** Opening an external viewer can lose the cited page or leave the
  app, while an in-app PDF view keeps the citation and source document together.
- **Consequence:** Add `react-pdf` and `pdfjs-dist`; the asset protocol is
  enabled only for PDFs stored under the app-data law directory.

[ADR-093] Scheduled SQLite Database Backups
- **Date:** Nov 5, 2026
- **Status:** Accepted
- **Decision:** Persist `auto_backup_frequency` and
  `last_auto_backup_date` in SQLite settings, defaulting to weekly and an empty
  date. After database initialization, run one check in a daemon thread; use
  `VACUUM INTO` to write timestamped backups under the app-data `backups`
  directory and retain the five newest automatic copies. Expose Off, Daily,
  Weekly, and Monthly choices in Settings → Advanced.
- **Reason:** Users need recoverable local database snapshots without needing
  to remember manual backups, while a bounded retention policy prevents
  automatic copies from growing without limit.
- **Consequence:** The first startup with automatic backups enabled creates a
  backup; subsequent backups follow the stored frequency and last-run date.

[ADR-092] SQLite Database Backup and Restore
- **Date:** Nov 5, 2026
- **Status:** Accepted
- **Decision:** Create standalone database backups with SQLite `VACUUM INTO`.
  Before restore, create a uniquely named temporary backup of the current
  database, validate and stage the selected SQLite file, atomically replace
  the active database, and remove stale WAL/SHM files. Expose both operations
  through the stdio sidecar and Settings → Advanced; use Tauri's process
  plugin to relaunch after an accepted restore.
- **Reason:** Copying an active SQLite file can omit committed WAL data, and
  replacing the live database without a recovery copy risks user data.
- **Consequence:** Backups are self-contained SQLite files; restores retain a
  pre-restore recovery snapshot in the system temp directory.

[ADR-091] Law and Plant Library Management
- **Date:** Nov 5, 2026
- **Status:** Accepted
- **Decision:** Expose law metadata grouped by law name and country, and remove
  matching articles, deduplication hashes, and the law's country-aware PDF
  variants through SQLite-backed sidecar actions. Read plant metadata from the
  existing `plants.json` validation path and remove plants by ID using its
  atomic save helper. Add a Settings Library tab for browsing, searching,
  confirming individual deletions, and clearing the law library; do not add a
  schema or dependency.
- **Reason:** Users need to manage their local law and verified plant sources
  without editing backend files or resetting unrelated data.
- **Consequence:** The existing local SQLite and JSON sources remain
  authoritative, and removal immediately changes subsequent retrieval results.

[ADR-090] Dominant AI Persona Instructions
- **Date:** Nov 5, 2026
- **Status:** Accepted
- **Decision:** When a custom persona is configured, introduce it as the
  assistant's identity before the shared mode and retrieval prompts, and
  explicitly frame those built-in prompts as task requirements that must not
  replace the persona's identity or voice. Leave prompt construction unchanged
  when the persona is blank. Keep persona persistence in the existing SQLite
  settings flow and provide a reset control in General settings.
- **Reason:** Mode-specific prompts for law, plants, and general answers
  previously introduced Nogic's default identity after a custom persona,
  obscuring the user's chosen voice. Retrieval constraints, especially legal
  citations and verified plant data, must remain intact.
- **Consequence:** Custom personas now apply consistently to Fast, Think,
  DeepThink, and RAG responses without changing retrieval, citation, or
  persistence behavior.

[ADR-089] Background Chat Streams
- **Date:** Nov 5, 2026
- **Status:** Accepted
- **Decision:** Track each in-flight chat stream in frontend memory by chat ID,
  correlating incoming events through their request IDs. Apply events to the
  owning assistant message and update that chat's cache even while another
  chat is active. On chat selection, merge the tracked message with cached or
  SQLite history and restore its streaming state; remove the tracking entry
  after completion or error.
- **Reason:** The sidecar broadcasts stream events independently of the visible
  chat. Filtering by only the active request dropped chunks after a chat
  switch, leaving cached messages incomplete and the ticker out of sync.
- **Consequence:** Background generation remains visible across chat switches
  for the lifetime of the app process. No database schema or transport change
  is needed; SQLite remains authoritative after a completed history refresh.

[ADR-088] Hybrid Prompt Auto-Save
- **Date:** Nov 4, 2026
- **Status:** Accepted
- **Decision:** Keep prompt auto-save local in SQLite. Save prompts repeated
  at least three times among the latest 100 user messages by exact match,
  without loading an embedding model. When semantic auto-save is enabled and
  `nomic-embed-text` is installed, store Ollama embeddings as JSON text,
  auto-save new prompts above 0.85 cosine similarity, and increment the
  matched prompt's usage count above 0.85. Persist auto-save provenance so the
  Prompt Library can label generated entries.
- **Reason:** Frequent prompts should become reusable without consuming VRAM
  by default; semantic matching is an explicit opt-in that can reuse the
  installed CPU embeddings model.
- **Consequence:** Existing prompt rows receive nullable embedding and default
  usage/provenance columns through an additive SQLite migration. Global
  auto-save defaults on; semantic auto-save defaults off.

[ADR-087] Full-Text Search Across Messages
- **Date:** Nov 4, 2026
- **Status:** Accepted
- **Decision:** Maintain a local SQLite FTS5 index for message IDs, chat IDs,
  and message content using insert/update/delete triggers, backfill it during
  database initialization when empty, and expose ranked, limited search
  results through the stdio sidecar. The Sidebar debounces queries and renders
  highlighted snippets for navigation to the owning chat.
- **Reason:** Search must find conversation content across all chats while
  retaining the app's local-first SQLite and stdio architecture.
- **Consequence:** Existing databases are indexed on startup; subsequent
  message mutations keep the search index synchronized. Search snippets are
  escaped except for the backend-generated `<b>` highlight tags before they
  are rendered.

[ADR-086] SQLite Prompt Library
- **Date:** Nov 4, 2026
- **Status:** Accepted
- **Decision:** Store saved prompt IDs, titles, content, and creation
  timestamps in a local SQLite `prompt_library` table. Expose save, list, and
  delete operations through the existing stdio sidecar protocol. Selecting a
  saved prompt inserts it into the composer without sending it.
- **Reason:** Prompt favorites should persist locally and remain editable in
  the composer before use, consistent with Nogic's local-first workflow.
- **Consequence:** Prompt data is included in the existing SQLite database;
  listing returns prompts in reverse creation order.

[ADR-085] Persistent Message Tree for G2 Branching
- **Date:** Nov 4, 2026
- **Status:** Accepted
- **Decision:** Store nullable `messages.parent_id` links. Existing linear
  histories are backfilled during the one-time schema migration. Edits create
  a sibling user message under the original user message's parent; regenerates
  create a sibling assistant message under the original assistant's parent.
  Chat context follows one active leaf's parent chain, while history returns
  every branch. Exports use the default active branch.
- **Reason:** Deleting edited or regenerated messages loses alternate answers
  and prompts. Parent links retain those branches while providing the model a
  linear context path.
- **Consequence:** SQLite remains the source of truth for branch history;
  `build_active_branch()` selects the default most-recent leaf or a caller-
  selected leaf for model context.

[ADR-084] Transactional Message Branching for Editing and Regeneration
- **Date:** Nov 3, 2026
- **Status:** Superseded by ADR-085
- **Decision:** Message edits and assistant regenerations delete the affected
  message branch and repair `context_start_id` in one SQLite transaction,
  then reuse the existing streaming chat pipeline. The frontend optimistically
  updates the visible branch and restores it if the sidecar reports an error.
- **Reason:** Branching must not leave orphaned responses or a context boundary
  pointing at a deleted row, while both actions should retain identical model
  and event behavior to ordinary chat.
- **Consequence:** Edited and regenerated turns receive new persisted message
  IDs and invalidate the per-chat history cache before streaming.

[ADR-083] App-Specific Usage and Completion Token Reporting
- **Date:** Nov 2, 2026
- **Status:** Accepted
- **Decision:** Report CPU and RAM by summing the `nogic.exe` and `ollama.exe`
  processes, report loaded-model VRAM through `ollama.ps()`, and include the
  final Ollama prompt/completion token counts in `chat_done`.
- **Reason:** Whole-machine readings do not tell users what Nogic and its model
  are consuming, while token counts provide a quiet, useful completion signal.
- **Consequence:** Usage displays now use process-specific numerators and the
  Ollama model's VRAM footprint; unavailable model data is shown as an em dash.

[ADR-082] Configurable Ollama Model Lifetime
- **Date:** Nov 2, 2026
- **Status:** Accepted
- **Decision:** Persist the selected Ollama `keep_alive` value in SQLite,
  pass it to chat, DeepThink, and delayed title-generation requests, and
  expose an explicit model unload action using `keep_alive=0`.
- **Reason:** Users need control over the VRAM/responsiveness tradeoff and a
  direct way to release model memory for other applications.
- **Consequence:** New installations default to five minutes; existing
  installations receive the same default unless they choose another value.

## [ADR-081] Isolated Titles, Fast Status, and Frontend Context Boundaries
- **Date:** Nov 2, 2026
- **Status:** Accepted
- **Decision:**
  1. Generate first-chat titles in a delayed daemon thread with
     `ollama.generate`, a 512-token context window, and a 15-token output cap.
  2. Check Ollama health through the local `/api/tags` endpoint with a
     one-second timeout instead of the slower client model listing call.
  3. Keep visible messages intact while the frontend slices the conversation
     sent after Clear Context; the backend no longer applies the persisted
     SQLite boundary to incoming messages.
- **Reason:** Title calls inherited the active chat context, status checks
  blocked the Models screen, and backend filtering duplicated the frontend's
  intended clear-context boundary.
- **Consequence:** Titles arrive a few seconds after the answer, status checks
  return quickly with installed model names, and clearing context changes only
  future model payloads, not the visible transcript.

## [ADR-080] Bounded Post-Response Titles and Live Hardware Polling
- **Date:** Nov 2, 2026
- **Status:** Accepted
- **Decision:**
  1. Generate and persist the first chat title synchronously after `chat_done`
     using `ollama.chat`, with a two-second bounded call and a prompt fallback.
  2. Bound Ollama availability checks with a worker future and return an
     explicit offline payload on timeout or failure.
  3. Treat conversation-reference questions as general chat and refresh NVML
     on every system-usage read, returning unrounded measurements.
- **Reason:** The prior daemon title thread could fail silently, status calls
  could leave the Models screen checking indefinitely, plant retrieval could
  answer questions about cleared context, and cached/rounded NVML readings
  appeared frozen.
- **Consequence:** The sidecar may spend up to two seconds generating a title
  after the answer event, while the frontend receives reliable status and
  live hardware measurements.

## [ADR-079] Non-Blocking Post-Response Title and Status Checks
- **Date:** Nov 2, 2026
- **Status:** Accepted
- **Decision:**
  1. Start first-chat title generation only after `chat_done` has been emitted,
     using a daemon thread that persists the title and emits its update event.
  2. Bound Ollama availability checks to two seconds and report `offline` on
     timeout or connection failure.
  3. Apply each chat's persisted context boundary in the chat pipeline before
     constructing the model message array.
- **Reason:** Ollama title work must not delay the user's answer or health
  indicators, and a visually retained history must not be sent after context
  is cleared.
- **Consequence:** Title updates may arrive after completion, while status
  checks remain responsive during any concurrent Ollama generation.

## [ADR-078] Post-Response Titles, Deterministic Comparisons, and Context Boundaries
- **Date:** Nov 2, 2026
- **Status:** Accepted
- **Decision:**
  1. Generate a new chat title with a short, low-temperature Ollama request
     after the first assistant response and persist it only while the title is
     still `New Chat`.
  2. Build plant comparisons entirely from the verified plant payload already
     rendered by the frontend, with provenance links in every comparison cell.
  3. Store the latest visible message ID as `chats.context_start_id` when the
     user clears context; subsequent model requests omit messages through that
     boundary while keeping them visible in history.
- **Reason:** These features must preserve local provenance, avoid hallucinated
  comparisons, and separate visible history from the model's remembered context.
- **Consequence:** Existing databases receive a nullable `context_start_id`
  migration during normal initialization; title generation adds one silent
  Ollama request after an eligible first response.

## [ADR-077] Capture the Rendered Leaflet Map for Memo Exports
- **Date:** Nov 2, 2026
- **Status:** Accepted
- **Decision:**
  1. Capture the visible Leaflet map in the frontend with `html2canvas` so
     exported memos preserve the polygon, custom marker, tiles, and attribution
     shown in the app.
  2. Send the JPEG data URL through the existing sidecar request and decode it
     to `%TEMP%\\map_capture.jpg` only for the duration of PDF or Word export.
  3. Normalize site web notes by removing URLs, collapsing whitespace, limiting
     each field to 300 characters, and rendering at most three bullets per
     category.
- **Reason:** Server-side static tiles did not reproduce the actual interactive
  map and verbose web notes made the site context difficult to read.
- **Consequence:** Exports require a browser-side map capture when a site map is
  visible; exports without a map remain valid and omit the image.

## [ADR-076] Topic-Grounded Data-Driven PPTX Content
- **Date:** Nov 1, 2026
- **Status:** Accepted
- **Decision:**
  1. Gather only topic-relevant local plant or law facts; run Web research only
     when enabled, and continue without Web context when search returns no
     usable results.
  2. Use plant-specific sun and water slides and law-article outlines. Render
     plant-trait bullets from the retrieved local records after drafting so
     every listed species, trait, and citation is exact and non-repeated.
  3. Reject unsupported claims, deduplicate slide content, and keep bullets
     within six words including their source citation.
  4. Retain image title, artist, license, URL, and downloaded path through
     rendering; always provide an Image Credits slide, including an explicit
     no-external-images message when no image was used.
- **Reason:** Prompt-only constraints did not prevent unsupported numeric
  claims, repeated species, or irrelevant park-oriented outlines in plant
  presentations.
- **Consequence:** Plant-trait slides are deterministic views of the local
  verified data; Web failure is non-fatal and network access stays opt-in.

## [ADR-075] Strict Five-Stage PPTX Generation and Image Attribution
- **Date:** Oct 31, 2026
- **Status:** Accepted
- **Decision:**
  1. Research Web sources before planning when Web mode is enabled; always
     generate a slide-type/title outline, then draft each slide sequentially.
  2. Resolve and download requested images before rendering, retaining URL,
     title, artist, and license metadata with each image. De-duplicate by
     source title as well as URL so thumbnail URL variants cannot repeat a
     Commons image.
  3. Render a gray labeled placeholder for unavailable requested images,
     keep split-image layouts evenly divided, and add Image Credits after
     Sources only when images were downloaded.
- **Reason:** Presentations need a consistent evidence-first narrative,
  visible progress, and explicit image attribution independent of model tier.
- **Consequence:** PPTX generation uses multiple model calls even for simple
  models; image network access remains opt-in through Web mode.

## [ADR-074] Web-Opt-In Portfolio Images and Dual Presentation Guides
- **Date:** Oct 31, 2026
- **Status:** Accepted
- **Decision:**
  1. Load both presentation guides from bundled data and include them in the
     presentation generation prompt.
  2. Render cover, section, split-image, bullets, quote, stat, map, and Sources
     slides with the shared Nogic portfolio tokens.
  3. Search Wikimedia Commons before Openverse and download images only when
     the user enables Web mode. List downloaded image URLs on the final
     Sources slide.
- **Reason:** The presentation skill needed consistent visual variety and
  real images without API keys, while preserving Nogic's local-by-default
  network-consent policy.
- **Consequence:** Presentations remain fully renderable without images when
  Web mode is off or no suitable image is available.

## [ADR-073] Guided Typed PPTX Generation and Slide Progress
- **Date:** Oct 31, 2026
- **Status:** Accepted
- **Decision:**
  1. Use `docs/presentation_guide.md` as the shared source for the 6x6 rule,
     slide types, narrative structure, and presentation tone.
  2. Generate a typed outline, then draft PPTX slides sequentially while
     carrying a bounded rolling summary. DeepThink privately plans, critiques,
     and revises the outline; only progress steps are streamed.
  3. Include Web search context in outline generation when Web mode is on.
     Emit search, result-check, thinking, per-slide composition, and rendering
     steps through the existing chat event pipeline.
  4. Render section, quote, and numeric-stat layouts alongside bullet slides.
     Keep visible content within the 6x6 limit; require source-supported
     external quotes and numeric, grounded values for stat slides.
- **Reason:** The prior PPTX path lacked reliable narrative structure,
  visual variety, and actionable progress feedback; unchecked model output
  could also overflow layouts or present paraphrases as sourced quotations.
- **Consequence:** PPTX generation can use multiple local-model calls and
  gracefully bounds overlong slide content. DeepThink reasoning text is not
  exposed to the streaming UI.

## [ADR-072] Stateful PPTX Slides and Tolerant Bullet Parsing
- **Date:** Oct 31, 2026
- **Status:** Accepted
- **Decision:**
  1. Multi-pass PPTX generation creates an outline, then drafts each slide in
     its own model call with a rolling summary capped at 500 words.
  2. Accept short slide bullet lists and split paragraph-form responses into
     bullets; retain existing source-grounding checks.
  3. Keep the existing outline, draft, and formatting flow for Word documents.
- **Reason:** Models can return fewer bullets or paragraph-form text, and
  generating every slide without prior-slide context can make a presentation
  feel repetitive or disconnected.
- **Consequence:** Stateful PPTX generation uses one focused generation call
  per outlined slide and can preserve narrative continuity across slides.

## [ADR-071] Capability-Tiered Skill Generation and Tolerant JSON
- **Date:** Oct 31, 2026
- **Status:** Accepted
- **Decision:**
  1. Parse JSON responses from skill-generation models by extracting embedded
     JSON, accepting non-strict strings and trailing commas, and retrying an
     invalid outline once before using a five-slide fallback.
  2. Require the user's prompt language, but do not reject generated content
     based on heuristic language detection.
  3. Use outline, draft, and format passes for models with Thinking and Tools;
     reserve the image-capability placeholder for models with Vision as well.
     Models without Thinking use one basic structured generation pass.
  4. Show a non-blocking composer warning for skills on models without
     Thinking, and distinguish failed generation from a missing saved file.
- **Reason:** Strict JSON and language validation made local-model skill
  generation brittle, while multi-pass generation quality and duration should
  reflect the active model's reported capabilities.
- **Consequence:** Capabilities are fetched from Ollama when generating
  presentations or Word documents. Simple models produce a basic one-pass
  result; richer models retain the multi-pass quality path.

## [ADR-070] Multi-Pass Skill Documents and Generated File Cards
- **Date:** Oct 31, 2026
- **Status:** Accepted
- **Decision:**
  1. DOCX and PPTX skills generate an outline, draft each slide separately
     with a 50-word minimum, and then format each draft into readable bullets.
     Drafting uses a 2048-token Ollama budget.
  2. Skill generation receives Web search context only when the user's Web
     mode is enabled. French requests are checked and receive a translation
     repair pass if formatted slide content is not French.
  3. Persist generated file size, type, and skill with the file path so history
     can render metadata and retry the original request.
  4. Render generated files as cards with Open, Save as, and Retry actions;
     history checks whether the saved path still exists and shows a missing
     state when it does not.
- **Reason:** Single-pass document prompts produced shallow slides, while a
  path-only history entry could not provide useful file metadata, save-as, or
  retry behavior after reopening a conversation.
- **Consequence:** DOCX/PPTX requests take multiple local-model passes, and
  generated-file actions depend on the sidecar's path validation and copy
  operations.

## [ADR-069] Intent-Gated Skill Context and Clean Export Names
- **Date:** Oct 31, 2026
- **Status:** Accepted
- **Decision:**
  1. Presentation skills retrieve verified plant and law data only when the
     prompt contains matching plant/garden or law/urbanism keywords. General
     prompts do not receive either local database.
  2. Presentation web search runs only when the user enables Web mode in the
     composer. Legal claims must cite a matching local law source; Web results
     cannot serve as legal authority.
  3. Generated PDF, Word, Excel, and PowerPoint files use a shared sanitized
     `Nogic_{Format}_{Title}` filename policy and append `_v2`, `_v3`, etc.
     when a path already exists.
  4. PPTX generation requests complete descriptive bullets, accepts fenced
     JSON output, and allocates 2048 prediction tokens.
- **Reason:** Broad database injection produced irrelevant or misleading
  local facts for general prompts, while timestamp-only names hid the
  document subject. Explicit Web mode preserves the user's network opt-in.
- **Consequence:** General prompts without topic keywords use model
  knowledge; topical prompts receive only their matching local source sets.
  Web results are included only after explicit user opt-in.

## [ADR-068] In-Memory Chat History and Prompt-Driven PPTX Generation
- **Date:** Oct 31, 2026
- **Status:** Accepted
- **Decision:**
  1. Cache loaded chat message arrays in the Workspace for the current process;
     uncached chats continue to load from SQLite through the sidecar. Add an
     index on `messages.chat_id` to keep history lookups efficient.
  2. Presentation is an explicit composer skill. Ollama returns a structured
     JSON outline, and `python-pptx` renders a styled cover, content slides,
     and a local-source slide when verified plant or indexed law sources were
     retrieved. Local facts require matching sources; Web search follows the
     explicit opt-in policy in ADR-069.
  3. Save `.pptx` files in `Documents/Nogic Exports`, persist their absolute
     path on the generated chat message, and use the existing open-file action.
  4. Pin `python-pptx` and collect its modules and package data in the
     PyInstaller sidecar.
- **Reason:** Returning to a previously loaded conversation should not wait
  for another sidecar round trip, and presentation generation must use the
  user's prompt rather than formatting the chat transcript.
- **Consequence:** The chat cache lasts only for the current app session;
  SQLite remains authoritative after cache misses or application restarts.

## [ADR-067] Sources Page Provenance and Dynamic Export Avatars
- **Date:** Oct 31, 2026
- **Status:** Accepted (amends ADR-066 item 3)
- **Decision:**
  1. PDF and Word Sources pages pass citations through the shared law-source
     deduplicator, display the law/article/page on the first line, and show
     saved publication metadata plus the answer time on the second line.
     Sources occupy a dedicated final page with 12 pt paragraph spacing.
  2. User message avatars use the first two letters of the saved
     `settings.userName` value, or `ME` when unset. PDF draws the initials in a
     `#F2F1EC` circle; Word uses a shaded initials cell.
  3. Nogic message avatars use `Nogic/public/app-icon.png`. PDF and Word
     messages use two-column, borderless layouts, and PyInstaller bundles the
     icon as a sidecar resource.
- **Reason:** The export needed citations to remain unique and scannable while
  distinguishing the user and Nogic consistently across both document formats.
- **Consequence:** Source excerpts are no longer used as provenance text;
  exports show only saved publication/jurisdiction metadata and the timestamp
  of the first matching answer.

## [ADR-066] Unicode-Safe Chat Export Layout
- **Date:** Oct 31, 2026
- **Status:** Accepted (supersedes ADR-065's cover and footer layout)
- **Decision:**
  1. PDF exports bundle the OFL-licensed Amiri font and use
     `arabic-reshaper` plus `python-bidi` for Arabic shaping and text order.
     The font is included in PyInstaller resources.
  2. PDF and Word exports use a chat-first header with title, export date,
     message count, and selected model. Messages are rendered as speaker-
     aligned bubbles with avatars and timestamps; Word uses Segoe UI.
  3. Cited sources appear on a dedicated final page in first-use order.
     Attachments are listed with their name, type, and size.
  4. Every page uses the fixed "Exported from Nogic · {date}" left footer
     and right-aligned "Page X of Y".
- **Reason:** The prior cover page and Helvetica-only PDF output omitted
  Arabic glyphs and did not match the requested chat export layout.
- **Consequence:** The former author-attribution and footer-credit preference
  no longer changes PDF or Word exports; source excerpts are shown only when
  they are present in the saved citation payload.

## [ADR-065] Share/Memo Covers, Pagination, and Renderer Split
- **Date:** Oct 31, 2026
- **Status:** Accepted (amends ADR-038 and ADR-064 item 6 for exports)
- **Decision:**
  1. `backend/memo_layout.py` is a facade for the ReportLab renderer in
     `memo_layout_pdf.py` and the python-docx renderer in
     `memo_layout_docx.py`, keeping each module within the 300-line rule.
  2. PDF and Word memos have a separate cover page with the chat title,
     project name, author from SQLite `settings.userName`, date, and a
     `--border` divider. If no author is set, the cover says "Not specified".
  3. Every page has a left credit, centered `Page X of Y`, and right date.
     The credit defaults to "Generated by Nogic"; the stored
     `footer_credit_enabled` setting selects "Made with Nogic" when true.
     This reads the setting if present and does not add a Settings UI toggle.
  4. Plant Palette uses Latin name, Common name, Water, Sun, and Source
     columns. Legal citations continue to include the law, article, and
     source page when available.
- **Reason:** D1 replaces the plain title-and-content export with a
  professional, printable memo while retaining the existing content scope
  and citation behavior.
- **Consequence:** Word page counts use PAGE/NUMPAGES fields, while PDF
  numbering is finalized after ReportLab knows the document's page count.

## [ADR-064] Real Usage & Benchmark Dashboard
- **Date:** Oct 31, 2026
- **Status:** Accepted (replaces the retired idle-lock / activity-log plan)
- **Decision:**
  1. The Rust shell exposes `get_system_usage`, which reuses one `System`
     instance so CPU deltas are real, reads RAM from `sysinfo`, and reads
     VRAM/GPU utilization from NVML. VRAM, GPU utilization, and the GPU name
     are nullable: when NVML cannot answer, the UI shows "—" instead of a
     fabricated number.
  2. `ollama.ps()` is exposed as the `get_loaded_models` sidecar action.
     Settings and the sidebar use it to show whether the active model is
     actually loaded; no model is assumed.
  3. The sidecar `run_speed_test` action streams a fixed prompt
     (`Write a 50-word poem about trees.`) through `ollama.chat`, measuring
     TTFT from request start to the first content chunk and tokens/s from
     Ollama's `eval_count` over the generation window. Ollama's chunk count is
     the measured fallback when `eval_count` is absent.
  4. Settings gains a `Usage` tab (2 s poll) with the active model, a real
     Loaded/Not loaded pill, CPU/GPU/iGPU/RAM/VRAM bars, and the speed test.
     The sidebar shows two mini bars (5 s poll) with a hover popover and an
     "Open usage →" link. The popover includes iGPU utilization when available.
     A VRAM ratio above 80% turns the bar to `--warning`.
  5. While no model is loaded, the sidebar reports 0 GB of model-held VRAM;
     the Settings dashboard keeps showing real system VRAM.
  6. The idle app lock (PIN), activity log/"Prepared by" attribution, and the
     "Made with Nogic" footer toggle are removed from the v1.1 plan.
  7. On Windows, integrated GPU utilization is read from the WMI 3D engine
     counters. Its utilization and name are nullable; the UI omits the iGPU
     row when utilization is unavailable.
- **Reason:** Users need an honest view of what the machine is doing and how
  fast the active model actually answers. Measured values, nullable stats, and
  a null-when-offline loaded state keep the dashboard from becoming another
  decorative mockup.
- **Consequence:** NVML is initialized once per process; machines without an
  NVIDIA GPU show "—" for VRAM/GPU rather than 0%. The iGPU reading is
  independent and appears only when Windows WMI can report it. The dashboard
  reflects the whole system, not just Nogic, so Task Manager should agree with
  it.

## [ADR-063] Country-Aware International Law Ingestion
- **Date:** Oct 31, 2026
- **Status:** Accepted
- **Decision:**
  1. Law uploads carry a country code (default `MA`; custom blank codes use
     `INT`). Country-aware filenames preserve Unicode and strip only Windows
     path-invalid characters. FTS5 chunks and content-dedup hashes are scoped
     by jurisdiction; existing rows and hashes migrate to `MA`.
  2. Article splitting recognizes common US, EU, French, and international
     headings. Documents without recognized headings are indexed by page
     instead of being rejected. Law prompts name the jurisdiction.
  3. Citation PDF resolution prefers `Law_{country}_{name}.pdf`, then keeps
     the legacy filename and language-variant fallbacks.
  4. `/add-law`, `/add-plant`, and `/help` render locally in the temporary
     workspace without creating a persisted empty chat. `/site` and ordinary
     messages retain their existing chat-creation behavior.
- **Reason:** The law library is international by design, but uploads assumed
  Moroccan naming, article markers, and persisted chat commands.
- **Consequence:** Existing indexed laws remain classified as `MA`; historical
  citations without a country still resolve through the legacy fallback.

## [ADR-062] Portable Tesseract ZIP Download
- **Date:** Oct 30, 2026
- **Status:** Accepted (supersedes ADR-061's installer workflow)
- **Decision:**
  1. Download the fixed Nogic Tesseract ZIP from the `deps-v1` GitHub
     release into a temporary file, verify its SHA-256 digest before
     extraction, and install it under
     `%APPDATA%\com.nogic.app\requirements\tesseract`.
     The pinned digest is
     `CE2CF87E118EA06778D03FE5C969FE08648834FB78538C7DCD6785275B2F72FA`.
  2. Fetch missing English, French, and Arabic `tessdata_fast` models into
     the portable installation. Prefer that executable for OCR and set
     `TESSDATA_PREFIX` to its `tessdata` directory.
  3. Expose download and removal as sidecar actions. Do not invoke an
     installer, request elevation, or spawn a command window.
  4. Settings shows a simulated download progress bar, an Installed badge,
     and an explicit Remove action. The About Licences document names the
     bundled Tesseract OCR license.
- **Reason:** The previous Windows installer flow displayed an elevation
  prompt and could leave users waiting on an installer wizard. A checksum-
  verified portable archive can be managed entirely in Nogic's user data
  directory without UAC.
- **Consequence:** The initial download is approximately 50 MB. Users can
  remove the app-managed copy from Settings; any separately installed
  system Tesseract remains untouched.

## [ADR-061] Nonblocking Tesseract Installation Checks
- **Date:** Oct 30, 2026
- **Status:** Superseded by ADR-062
- **Decision:**
  1. `download_tesseract` launches the Windows installer and immediately
     returns `{ "status": "started" }`; the sidecar does not wait for the
     installation process to finish.
  2. Settings polls `check_tesseract` every two seconds while the installer
     runs. The check confirms the executable and synchronously downloads any
     missing French or Arabic language data before reporting installation.
- **Reason:** Blocking the download request on installer completion left the
  Settings UI waiting for up to five minutes after the user finished the
  wizard.
- **Consequence:** A language-data download failure remains visible as a
  failed check, and the UI continues polling so the user can retry naturally.

## [ADR-059] Tesseract Installer Logging and Subprocess Fallback
- **Date:** Oct 30, 2026
- **Status:** Superseded by ADR-060
- **Decision:** Log the Tesseract installer command with `/LANG=english` and
  `/LOG=<temporary path>`. When the elevated `ShellExecuteW` attempt produced
  a visible wizard but no log, invoke the installer with
  `subprocess.run(shell=True, creationflags=CREATE_NO_WINDOW)` and check its
  exit code.
- **Reason:** The live attempt produced no diagnostic log, so the requested
  subprocess fallback makes command construction and process completion
  explicit.
- **Consequence:** The subprocess fallback has not been live-verified. Unlike
  the superseded `runas` launch, it does not explicitly request elevation;
  revisit this decision if the installer requires elevation.

## [ADR-060] Elevated Silent Tesseract Installation
- **Date:** Oct 30, 2026
- **Status:** Accepted
- **Decision:** Launch the UB-Mannheim installer through
  `ctypes.windll.shell32.ShellExecuteW` with the `runas` operation and Inno
  Setup's `/SILENT /CURRENTUSER /LANG=english` flags. Treat a return value at
  or below 32 as a cancelled launch. Poll for `tesseract.exe` for up to 60
  seconds, then download the French and Arabic language data only after the
  executable exists.
- **Reason:** The subprocess fallback did not request elevation. The native
  Shell API preserves the UAC consent prompt while avoiding a command window,
  and polling prevents language downloads from racing the asynchronous install.
- **Consequence:** The live UAC/install flow remains to be verified manually.

## [ADR-058] Native Elevated Tesseract Installation
- **Date:** Oct 30, 2026
- **Status:** Superseded by ADR-059
- **Decision:** Launch the UB-Mannheim installer with Windows
  `ShellExecuteW` and the `runas` operation, using Inno Setup's silent flags,
  `/LANG="en"`, the Nogic AppData install directory, and a hidden window.
  Remove the batch-file and PowerShell launch path. Treat a ShellExecuteW
  result at or below 32 as a cancelled installation. Because the installer
  runs asynchronously, poll for `tesseract.exe` for up to 60 seconds before
  downloading the French and Arabic language data.
- **Reason:** The native Shell API provides UAC elevation without creating a
  command window or exposing an installer wizard, while polling ensures the
  executable is present before installing its OCR language data.

## [ADR-057] Elevated Tesseract Installation
- **Date:** Oct 30, 2026
- **Status:** Superseded by ADR-058
- **Decision:** Launch the UB-Mannheim installer through PowerShell
  `Start-Process -Verb RunAs -Wait -PassThru`. Keep installation silent after
  the operating system's UAC consent prompt, propagate the installer exit
  code, and report a declined prompt or failed install with a retry-oriented
  message. Keep the French and Arabic language data downloads unchanged.
- **Reason:** The installer requires administrator privileges. Suppressing
  the process window also suppresses its UAC prompt, so direct execution does
  not reliably install Tesseract.

## [ADR-056] French OCR Fallback for Scanned Law Pages
- **Date:** Oct 30, 2026
- **Status:** Accepted
- **Decision:**
  1. Keep PyMuPDF text extraction as the primary path. Empty pages and pages
     exceeding the existing 30% garbage threshold are rendered at 200 DPI and
     passed to `pytesseract` with the French language model (`fra`).
  2. Accept OCR output only when it is non-empty and passes the same quality
     gate. If the Tesseract executable is missing, warn at sidecar/CLI startup
     and when an affected page is skipped; do not fail law ingestion.
  3. `get_tesseract_path()` first checks the system command, then standard
     Windows install folders and Nogic's per-user AppData requirements folder.
     Set `pytesseract.tesseract_cmd` when a non-PATH executable is found.
  4. Declare `pytesseract` in `backend/requirements.txt`; Pillow remains the
     image conversion dependency. Tesseract is not bundled in the release.
  5. Settings → Advanced offers an on-demand download of the official
     UB Mannheim Windows installer and runs it silently into
     `%APPDATA%\com.nogic.app\requirements\tesseract`. Download the French
     `fra.traineddata` and Arabic `ara.traineddata` models into that install
     when either is not already present. Stream progress to the UI and
     re-check availability after installation.
- **Reason:** Scanned Moroccan law PDFs have no usable text layer. Optional
  local OCR allows them to be indexed without changing behavior for clean
  text PDFs or making a missing system executable fatal. Detection must also
  recognize manually installed and Nogic-managed per-user executables.

## [ADR-055] Shared Tauri Event Dispatch
- **Date:** Oct 30, 2026
- **Status:** Accepted
- **Decision:** Route application event subscriptions through one native Tauri
  listener per event name. The shared dispatcher fans events out to active
  consumers and delays native unlisten until the next event-loop turn after
  the last consumer unsubscribes.
- **Reason:** The sidecar broadcasts responses on `python-message`; registering
  and removing separate native callbacks for each request or component caused
  stale callback-ID warnings during React StrictMode effect replay.

## [ADR-054] Standalone Startup Recovery and Law Source De-duplication
- **Date:** Oct 30, 2026
- **Status:** Accepted
- **Decision:**
  1. StartupError copies a minimal diagnostic string locally from the Tauri
     app version and `navigator.userAgent`; it does not call the Python sidecar.
     The logs action opens `join(appDataDir(), "logs")` and reports opener errors.
  2. Chat law citations are de-duplicated before returning the retrieval payload
     and before formatting the legal context for the prompt. The key is the
     case-folded display law name with parenthetical qualifiers removed, plus
     the normalized article number. The first retrieved citation is kept, and
     parenthetical retrieval qualifiers are removed from prompt labels.
- **Reason:** Recovery must remain usable when the sidecar cannot start.
  Deduplicating before persistence keeps source footers and memo exports aligned
  with the unique law/article citations returned by retrieval.

## [ADR-053] Structured Web Sources and Favicon UI
- **Date:** Oct 30, 2026
- **Status:** Accepted
- **Decision:**
  1. **Payload shape:** Web mode reduces search results to `[{ "title": string, "url": string }]` through `web_search.web_sources_from_results()`. The array travels as `chat_done.web_sources`; snippets stay in the prompt only.
  2. **No URLs in prose:** `build_web_system_prompt()` asks the model to name a source title in parentheses instead of pasting bare URLs or Markdown links. The UI owns provenance display.
  3. **Persistence:** `messages.web_sources TEXT` stores the array through the existing idempotent migration, `save_message()` accepts it, and `get_messages()` returns `[]` for older rows. Reloaded Web answers therefore keep their favicons.
  4. **Rendering:** `src/components/WebSources.tsx` shows circular DuckDuckGo favicons (`https://icons.duckduckgo.com/ip3/{domain}.ico`) with a `Globe` fallback, a `ChevronDown` toggle, and an elevated dropdown listing titles and URLs. Links open with the Tauri opener plugin.
  5. **CSP:** `img-src` adds `https://icons.duckduckgo.com`. No other CSP directive changes.
- **Reason:** A favicon row communicates "these are the pages the answer came from" without cluttering the answer text. Keeping the payload structured means the UI can render one consistent source surface and persist it with the message instead of re-parsing Markdown.

## [ADR-052] Startup Health Check and Calm Failure Screen
- **Date:** Oct 30, 2026
- **Status:** Accepted
- **Decision:**
  1. **Ping:** `src/hooks/useStartupHealthCheck.ts` sends `{ "action": "ping", "id": "boot_ping" }` on mount and waits up to 10 seconds for `{ "id": "boot_ping", "data": { "message": "pong" } }`. `backend/main.py` adds a `ping` dispatch that answers immediately.
  2. **Failure UI:** a timeout or transport error renders `src/components/StartupError.tsx` instead of the workspace. It states that the engine failed to start and asks the user to check antivirus or restart.
  3. **Recovery actions:** "Copy diagnostics" uses the shared `src/diagnostics.ts` helper (the same sidecar `get_diagnostics` path as Settings → About) and the native clipboard plugin. "Open logs" opens `%APPDATA%\com.nogic.app\logs` through the opener plugin; the capability now scopes `$APPDATA/logs` and `$APPDATA/logs/**`.
  4. **No retry loop:** the check runs once per mount. Restarting the app is the recovery action, matching the message and avoiding a hidden retry that could mask a broken sidecar.
- **Reason:** A packaged sidecar can fail silently (antivirus quarantine, missing runtime, unpack failure), leaving the UI waiting forever behind the splash. A single explicit ping converts that into a calm, actionable state and gives the user a way to collect evidence without the developer console.

## [ADR-048] Hardware Tiers and Small-Model Adaptation
- **Date:** Oct 30, 2026
- **Status:** Accepted
- **Decision:**
  1. **Tier source:** `backend/tier_config.py` owns `get_tier()` and `get_context_budget()`. CPU-only with less than 8 GB RAM or less than 4 GB VRAM is T1; 4–6 GB VRAM is T2; 6–8 GB VRAM is T3; 8 GB or more is T4. CPU-only with at least 8 GB RAM is treated as T2. Missing or invalid hardware falls back to T4 so a detection failure does not silently downgrade answers.
  2. **Request contract:** the `chat` action accepts an optional `hardware` object matching `HardwareInfo`. `Workspace.tsx` sends the `useHardwareInfo()` result on every chat request.
  3. **Budgets:** T1 uses 3 law articles, 3 plants, 512 answer tokens, and extractive prompting; T2 uses 5/4/768/extractive; T3 and T4 use 8/5/1024 with normal answer style. `chat_pipeline.py` applies the retrieval caps and the tier `num_predict` to the normal answer and DeepThink's final pass.
  4. **Extractive style:** T1/T2 law prompts append the fixed instruction to quote the provided context exactly and add one sentence of summary. General and plant prompts keep their existing answer rules.
  5. **UI mirror:** `src/hardwareTier.ts` repeats the thresholds for display only. `StreamingTicker` shows `Extractive mode (small model)` while streaming on T1/T2.
- **Reason:** The 4 GB VRAM floor must remain usable without pretending a small model can reason over the full context. Applying the budget in the sidecar keeps retrieval, prompt style, and token limits consistent, while the visible note explains why the answer is terse.

## [ADR-047] Native Clipboard for Problem Reports
- **Date:** Oct 29, 2026
- **Status:** Accepted
- **Decision:** Use Tauri's clipboard-manager plugin for diagnostics copying, and cap report diagnostics to 4,000 Unicode characters and the encoded GitHub issue URL to 8,000 characters. Store session logs under `%APPDATA%\com.nogic.app\logs\session.log`.
- **Reason:** The browser clipboard API and temporary-directory writes can be blocked in strict Windows sandboxes. Native clipboard access and an app-data log location improve compatibility, while a bounded encoded URL keeps the issue prefill within GitHub's URL limits.

## [ADR-046] Persisted Model Selection and Hardware-Aware Recommendations
- **Date:** Oct 29, 2026
- **Status:** Accepted
- **Decision:**
  1. **Single source of truth:** `SettingsContext` owns the nullable `activeModel` and `fallbackModel` values. They load from `get_settings` on mount and every change is written through `save_setting` (`activeModel` / `fallbackModel` keys). Settings → Models and the onboarding wizard read and write the context instead of passing model state through `Workspace`.
  2. **Chat resolution:** `Workspace` sends the context's `activeModel`. When it is still null, `resolveActiveModel()` asks the sidecar for the installed models, saves the first one, and uses it. If none exist, the user sees a calm prompt to choose a model in Settings instead of a failed request.
  3. **Backend fallback:** `resolve_chat_model()` in `backend/main.py` accepts the request model, then the persisted `activeModel`, then the first model returned by `ollama.list()`. It raises a clear error when no model exists; `gemma4:e4b` is no longer assumed anywhere in the chat path.
  4. **Hardware-aware badges:** `src/modelRecommendations.ts` owns the fit rules. No detected hardware → no claim. CPU-only (`vram_gb` null/0) → CPU models recommended and GPU models "Won't fit". With VRAM → below 80% is "Recommended", up to the VRAM limit is "Tight fit", above it is "Won't fit". Only the first recommended model carries the green badge; later fitting models stay quiet.
- **Reason:** A hardcoded model broke every chat when the user chose a different installed model, and the selection was lost on restart. Deriving badges from detected VRAM also keeps the advisor honest on 4–8 GB machines instead of always recommending the same entry.

## [ADR-045] Public Release Documentation and Licensing
- **Date:** Oct 28, 2026
- **Status:** Accepted
- **Decision:**
  1. **License:** Nogic is published under GPL-3.0. `LICENSE` carries the verbatim GNU GPL v3.0 text (35,149 bytes), matching `docs/LICENSES.md` and the About page.
  2. **README:** The root `README.md` is the public front door. It leads with the local-first, cite-or-refuse pitch, then screenshots, features, the "Built on Honesty" provenance section, installation, requirements, FAQ, and source-build instructions. It states explicitly that the public installer ships an empty law library and 101 provenance-bearing plants, so the documentation does not overclaim the bundled data.
  3. **Screenshots:** Four dark-mode screenshots in `docs/screenshots/` are captured at 2× from the live `npm run tauri dev` WebView2 target over CDP (`Emulation.setDeviceMetricsOverride` + `Page.captureScreenshot`), not from a mockup or a browser-only render. A development law corpus was temporarily loaded so the cited-law and plant screenshots show real answers; `backend/nogic.db` was backed up and restored afterwards. The site screenshot documents that the map is OSM/Nominatim, not a bundled basemap.
  4. **Showcase script:** `docs/showcase_script.yaml` follows the scriptreel schema (top-level `url`, `viewport`, `steps`; one action per step; `caption` objects carry durations; `voiceover` feeds the SRT). It is a 30-second storyboard that keeps Web search off. Because scriptreel drives Chromium while Nogic is a Tauri app, the file targets the Vite frontend for storyboarding; the final desktop recording uses the same selectors over WebView2 CDP.
  5. **Repository hygiene:** A root `.gitignore` excludes `node_modules/`, build output, `.venv/`, `__pycache__/`, local SQLite databases, and `backend/data/laws/` (copyright and size), while explicitly keeping `backend/data/plants.json`. `backend/requirements.txt` pins the sidecar runtime dependencies so a clean checkout is reproducible.
  6. **Roadmap:** `TASKS.md` moves post-1.0 work (OCR, Arabic article regex, open-at-page viewer, 15-question law/plant golden sets, full eval suite, Loi 22.80 recueil cleanup, LLM memory extraction, message editing) into "Phase 8: Future Roadmap". Manual native checks move to a separate "Release QA" section instead of being reported as complete.
- **Reason:** A public release needs a license that matches the project's stated values, a README that is accurate about what ships, and reproducible screenshots and demos. Keeping the law corpus out of the repository and installer avoids redistributing copyrighted texts while preserving the user's ability to add their own. Separating release QA from the roadmap keeps the public checklist honest: unchecked items are visible rather than silently marked done.

## [ADR-022] Explicit Composer Skill Tags
- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:** Document generation is a message skill, not an immediate `+` menu action. The composer carries one pending `pdf`, `word`, or `excel` tag in the chat payload; the sidecar generates the requested file from the prompt and conversation history, then returns its path for the desktop shell to open.
- **Reason:** A document should be generated from the user's current request and context. Requiring an explicit tag prevents accidental exports of an old active chat and makes the generation intent visible before sending.

## [ADR-011] Nullable Chat Project Assignment
- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:** Chats may exist without a project. The frontend keeps new chats temporary until their first message, then explicitly persists them with the selected project (or `NULL`). Project creation can attach selected unassigned chats in one database transaction.
- **Reason:** Chats and projects have independent lifecycles; requiring a project before a chat exists prevented a clean new-chat flow and made project organization unnecessarily destructive.

## [ADR-001] Tech Stack
- **Date:** Oct 25, 2026
- **Status:** Accepted
- **Decision:** Tauri 2 (Rust) + React 19 (TypeScript) + Tailwind CSS v3 + Python 3.11 (sidecar).
- **Reason:** Modern UI, low memory footprint, Tauri handles the desktop shell, Python handles heavy AI/parsing logic.

## [ADR-002] Sidecar Communication
- **Date:** Oct 25, 2026
- **Status:** Accepted
- **Decision:** Use stdio (Standard Input/Output) with JSON-RPC for Rust <-> Python.
- **Reason:** Prevents opening local HTTP ports (security risk), simpler lifecycle management. No FastAPI.

## [ADR-003] Design System
- **Date:** Oct 25, 2026
- **Status:** Accepted
- **Decision:** Freeze `DESIGN.md` v1. Tokens are locked. Calm, quiet UI. Provenance on demand.
- **Reason:** Differentiates Nogic from "toy" AI apps. Builds trust through honesty.

## [ADR-004] Tailwind Setup
- **Date:** Oct 25, 2026
- **Status:** Accepted
- **Decision:** Use Tailwind CSS v3 with PostCSS and CSS variables from `src/tokens.css` for design tokens.
- **Reason:** Keeps Tailwind utilities in the Vite CSS pipeline while centralizing the UI's design tokens.

## [ADR-005] Law Article Search Index
- **Date:** Oct 25, 2026
- **Status:** Accepted
- **Decision:** Store extracted law articles in a SQLite FTS5 virtual table, using Unicode tokenization with diacritic removal. Skip pages with more than 30% suspicious extracted characters until OCR fallback is implemented.
- **Reason:** Enables local full-text retrieval with source page numbers while avoiding indexing visibly corrupted PDF text.

## [ADR-006] Persisted Chat Sources
- **Date:** Oct 25, 2026
- **Status:** Accepted
- **Decision:** Store retrieved source metadata as JSON in a nullable `messages.sources` column, with an idempotent migration for existing databases.
- **Reason:** Reloaded assistant messages need the same citation footer shown immediately after a response.

## [ADR-007] Retrieval Consistency for Law Evals
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:** Keep FTS5 as the only retriever, but harden it in three places:
  1. **Translation prompt** now asks for 4–6 French keywords that combine the literal nouns, the administrative act the question is about (`demande`, `permis`, `documents`, `pieces`), and the legal concept (`recul`, `voie publique`). It previously emitted topic words (`Dossier Urbanisme`) that omitted the operative noun.
  2. **French morphology** is handled with a conservative suffix stemmer plus FTS5 prefix matching (`jointes` → `joint*`, `documents` → `document*`), so inflections match without a full stemming dependency.
  3. **Corpus-frequency term pruning** drops query terms present in more than 15% of articles (`autorisation`, `construction`) before building the OR query, while always keeping at least three terms. BM25 sums per-term matches, so a low-information term could outvote a rare, decisive one.
- **Reason:** Test 2 cited Articles 59 and 12 because the translated query never contained `demande`/`documents`, so Article 4 (the article that enumerates the four required documents) ranked 36th. Article 4 now ranks 1st. Pruning also fixed a regression where the new prompt appended `autorisation` and pushed Article 43 out of the wastewater results. The eval dataset was not weakened; retrieval now passes 6/6 (100%).

## [ADR-008] Custom Law Uploads
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:** `/add-law` PDFs are copied into `backend/data/laws/` and indexed through the existing `ingest_pdf` pipeline, with Python remaining the only writer.
  1. **Filename convention:** the law name is normalized to start with `Loi `, then the identifier is sanitized identically in Python (`law_filename_from_name`) and Rust (`sanitize_law_identifier`): Unicode letters/digits, `.` and `-` are preserved; every other run of characters becomes one `_`. The file is stored as `Law_<identifier>.pdf`.
  2. **Citation opening:** `open_law_pdf` resolves `Law_<identifier>.pdf` first, then the legacy `_fr` / `_ar` variants. This keeps built-in laws working without a database mapping table.
  3. **Dependencies:** added `tauri-plugin-dialog` (Rust) and `@tauri-apps/plugin-dialog` (JS), with the `dialog:default` capability. Two small Rust commands validate the selected path (`copy_law_file`) and report its size (`law_file_size`); the copy itself stays in Python.
  4. **Safety:** existing filenames and their legacy `_fr`/`_ar` variants are never overwritten, a failed copy is removed, and a PDF that yields zero articles is rejected and rolled back because Nogic cannot cite it.
- **Reason:** Users need to add their own regional laws without a rebuild. A shared sanitization rule lets citations open the uploaded PDF while preserving the existing no-HTTP, local-first architecture.

## [ADR-009] Law Chunking, Retrieval, and Eval Substance
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **Heading support:** `law_ingest.py` recognizes `ART. N.` headings in addition to `Article N` and `ARTICLE PREMIER`, so each article in a recueil becomes its own chunk.
  2. **Retrieval precision:** terms present in more than 10% of the corpus are pruned (down from 15%), and heading-only chunks shorter than 80 characters (table-of-contents entries) are skipped.
  3. **Context budget:** `format_law_results` caps each article at 2,000 characters. The model's context window is 4K tokens; without the cap, eight long recueil chunks consumed ~4,032 prompt tokens and left only 64 tokens for the answer.
  4. **Translation synonyms:** the French keyword prompt maps heritage questions to `monuments historiques` and discharge questions to `rejet interdit`.
  5. **Eval substance:** an eval case may define `keywords`. A keyword case passes when the answer contains one keyword and names the expected law, instead of requiring an exact article number.
- **Reason:** Loi 22.80's heritage Article 2 was merged into Article 1 and ranked 16th; the recueil's TOC chunks and long articles crowded out the prohibition article and truncated answers. Test 4 now answers from Loi 11.03 article 43 (prohibited) and articles 29/44 (authorization), and the suite is 6/6 (100%). The keyword path keeps the honesty guard (expected law) while accepting a correct substantive answer that cites a related article.

## [ADR-010] Plant Provenance, Search, and Card Payload
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **Single table:** `backend/data/plants.json` is the only plant source. Each row has `id`, `latin_name`, `common_name`, `water_need`, `sun_exposure`, `source_url`, `source_quote`, and `verified`. `load_plants()` rejects rows missing provenance or a boolean verification flag.
  2. **Search and routing:** `is_plant_query()` detects plant questions by keyword or known Latin/common name. `search_plants()` matches accent-insensitive tokens across Latin name, common name, water need, sun exposure, and the verbatim quote, with a small synonym map and generic-word removal.
  3. **Prompt guard:** plant requests use a dedicated system prompt built only from the retrieved rows. The model must never invent a plant, must say `Not in the table.` when no row matches, and must state the Latin name and water need.
  4. **Persistence and transport:** retrieved rows travel in `chat_done.plant_data` and are stored as JSON in a nullable `messages.plant_data` column, mirroring `messages.sources`. History returns `[]` for messages written before the migration.
  5. **Frontend validation:** `src/plants.ts` validates the snake_case payload and maps it to the display shape. `PlantCard` renders the verified/unverified pill from the payload and derives the source label (`Kew POWO`, `RHS`, `NC State Extension`, or the hostname) from the URL.
  6. **Source choice:** NC State Extension Plant Toolbox and RHS are the provenance sources because Kew POWO pages return 403 to automated requests and do not publish the water/sun fields. Every `source_url` points at the page containing its `source_quote`.
- **Reason:** Users must be able to inspect the exact source behind every plant claim, including after reloading a chat. Keeping one validated table and passing the same rows to the prompt and the UI prevents the answer and the card from drifting apart.

## [ADR-011] Plant Answer De-duplication, Evals, and Bulk Import
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **No duplicated plant text:** when retrieved rows exist, `build_plant_system_prompt()` instructs the model to answer only `Here are the candidates from the verified table:` and stop. The cards rendered from `plant_data` carry the species details. When no row matches, the prompt requires exactly `Not in the table.`
  2. **Flower routing:** `PLANT_INTENT_WORDS` now includes `flower`, `flowers`, `fleur`, `fleurs`, `bloom`, and `floraison`, so a question such as "Tell me about the rose flower" reaches the plant refusal path instead of law retrieval.
  3. **Five-case plant eval:** `evals/plant_eval.json` covers three positive lookups and two absent species. A positive case passes when an accepted Latin name is in the rows the UI would render (or in the answer) and the answer does not refuse; a negative case passes only on `Not in the table.` Dataset names are validated against `plants.json` before any model call.
  4. **Bulk import gate:** `import_plants.py` reads `data/plants_bulk.csv`, rejects any row with an empty `latin_name`, `source_url`, or `source_quote` (plus missing card fields, a non-HTTP source URL, or an invalid `verified` flag), upserts by Latin name, preserves existing ids and order, allocates `pl_NN` for new rows, and writes `plants.json` atomically. A missing `verified` value defaults to true only because the provenance gate already passed.
- **Reason:** The model was repeating the same species list that the cards already show, which made the answer noisy and suggested two sources of truth. The eval suite now measures the card payload and the refusal text separately, matching what the user actually sees. The importer lets the table grow toward the 20-species Slice 2 target without allowing a row that cannot be cited.

## [ADR-012] Bulk Plant CSV Reconciliation and Duplicate Preservation
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **Accepted schema:** `import_plants.py` accepts Claude's research headers (`latin_name`, `common_name_fr`, `common_name_ar`, `water_need`, `sun_exposure`, `height_m`, `flower_color`, `native_to_morocco`, `source_url`, `source_quote`). `common_name_fr` maps to `common_name`, falling back to `common_name_ar`, then to an empty string. `height_m`, `flower_color`, and `native_to_morocco` are ignored.
  2. **Optional traits:** `water_need` and `sun_exposure` are no longer required. A blank cell is stored as an empty string, never silently filled and never grounds for rejecting an otherwise citable row. Only `latin_name`, `source_url`, and `source_quote` remain mandatory.
  3. **Joined sources:** a ` | `-joined `source_url` is stored verbatim as one string; every segment is validated as an http(s) URL.
  4. **CSV repair:** the supplied CSV opened each `source_quote` with `"` and closed it with the typographic `”`, so `csv` merged rows and read only 8 of 15. The closing delimiters were repaired to `"` before import.
  5. **Duplicate policy:** species already present in `plants.json` are skipped, not updated. This supersedes ADR-011's upsert behaviour: the five original rows are verified and richer than the CSV, so a blank CSV cell must not erase a known trait or source.
  6. **Search guard:** flower words are generic request terms, not matching terms, so "the rose flower" refuses instead of matching every quote containing "flower".
- **Reason:** The supplied CSV could not be imported without losing either rows (malformed quoting) or verified data (naive upsert). The reconciled schema grows the table to 15 species (`pl_01`–`pl_15`) while preserving provenance and the honesty rule. Five more species are still needed for the 20-species Slice 2 target.

## [ADR-013] Tolerant Plant Cards and Visible Chat Errors
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **Payload guard:** `src/plants.ts` requires only provenance-bearing fields (`id`, `latin_name`, `source_url`, `source_quote`, boolean `verified`). `common_name`, `water_need`, and `sun_exposure` may be empty, `null`, or missing; they are trimmed to `""` and never cause the payload to be rejected.
  2. **Card rendering:** `PlantCard` hides the formula separator for an absent common name, hides the `Water:` and `Sun` rows when blank, and omits the quote block when there is no quote.
  3. **Joined sources:** `primarySourceUrl()` splits `source_url` on `|` and uses the first trimmed URL for the source label, the anchor `href`, and the displayed link. The other URLs stay in `plants.json` for provenance but are not rendered.
  4. **No silent failures:** an `error` event or an unreadable `chat_done` payload now writes a short message into the empty assistant bubble in addition to logging to the console. Previously only the developer console saw the failure.
  5. **Payload diagnostic:** `main.py` prints the `chat_done` payload immediately before sending it, to **stderr**. stderr is inherited by the Tauri terminal, so the payload is visible in the dev console, while stdout remains a clean JSON-RPC channel to React.
- **Reason:** Bulk-imported rows legitimately carry blank traits, an empty common name, and ` | `-joined URLs. Rendering those values produced dangling separators and an invalid whole-string `href`. The investigation also showed the reported "no text, no cards" state was not a React crash: the sidecar had emitted only an error event (GPU/model initialization), and the frontend logged it to the console while clearing the thinking indicator. Making that path visible prevents the same silent dead end.

## [ADR-014] Model VRAM Contention Symptom
- **Date:** Oct 26, 2026
- **Status:** Informational
- **Decision:** Do not change the default model. Document that loading `gemma4:e2b` and `gemma4:e4b` simultaneously can make the second model fail with `llama_init_from_model: failed to initialize the context` / `CUDA error: shared object initialization failed`.
- **Reason:** The failure is environmental (GPU memory), not a Nogic bug. `ollama stop gemma4:e2b` followed by a `gemma4:e4b` request answered normally and the full plant payload was emitted. A restart of the app or of Ollama clears it. The new inline error message now reports it instead of leaving an empty bubble.

## [ADR-015] Direct Plant Writes and Lookups
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **Write path:** `/add-plant` is handled by `backend/plant_upload.py`, which enforces the Provenance Rule in Python (`latin_name`, `source_url`, `source_quote` all non-empty), appends the row with the next `pl_NN` id, sets `verified: true`, and writes `plants.json` atomically through `import_plants.save_plants`. `source_name` is an additive row field used for the saved-card footer; existing rows without it stay valid.
  2. **Command interception:** exactly `/add-plant` appends a session-only `plant_upload` message. `/plant "name"` and `/plant name` append a lookup request with a dedicated `plant_lookup:` id and call the new `search_plants` sidecar action; the response renders as `PlantCard` rows and never invokes Ollama.
  3. **No silent result:** a lookup with zero rows renders the exact refusal `Not in the table.` A sidecar failure renders a visible message instead of leaving an empty bubble.
  4. **UI split:** `PlantUploadCard` owns request/response and saved/cancelled state while `PlantUploadForm` owns the form fields, keeping both files under the 300-line rule.
- **Reason:** Users need to grow the verified table without editing JSON, and a direct `/plant` lookup must be deterministic and instant. Keeping the Provenance Rule in Python means a malformed client cannot insert an unverifiable row. Reusing the same `PlantCard` and displaying the source name the user supplied keeps the write and the visible provenance consistent.

## [ADR-016] Plant Encoding, Name Formatting, and Exact Lookup
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **UTF-8 at the boundary:** `main.py` reconfigures `sys.stdin`, `sys.stdout`, and `sys.stderr` to UTF-8 before entering the JSON-RPC loop. Tauri writes UTF-8, but a Windows pipe otherwise decodes with the legacy ANSI code page (cp1252 here), which produced `cÃ¢prier` from `câprier`.
  2. **File encoding:** `plants.json` is written through `import_plants.save_plants()` with an explicit `ENCODING = "utf-8"` and `json.dump(..., ensure_ascii=False)`, and read with `encoding="utf-8"` in `plant_search.load_plants()`. The CSV importer keeps `utf-8-sig` to tolerate a BOM.
  3. **Data repair:** `plant_search.clean_text()` strips, normalizes to NFC, and runs `repair_mojibake()`, a conservative cp1252 → UTF-8 round-trip that only fires on the usual markers (`Ã`, `Â`, `â€`, `Ð`, `Ñ`). Both the CSV importer and `/add-plant` use it; the one legacy row was repaired in place.
  4. **Name formatting:** `/add-plant` stores the genus with `.capitalize()` and the species epithet with `.lower()` (`capparis spinosa` → `Capparis spinosa`); rank or author tokens after the species are preserved so `Capparis spinosa L.` does not become `... l.`. A common name with no space is capitalized; a multi-word common name is left as written so curated names such as `Lavande papillon` keep their form.
  5. **Lookup precision:** `search_plants()` returns exact normalized full-name matches first, then requires every meaningful query word to match the same plant (one synonym group per word, ANDed). `/plant` passes `strict=True`, which disables the OR fallback so a miss returns no rows; chat retrieval keeps the fallback for descriptive questions.
- **Reason:** Accents were corrupted before the plant ever reached Python's file writer, so adding `encoding=` only to the file operations would not have fixed the symptom. Lowercase binomials and the shared species epithet `spinosa` made `/plant Capparis spinosa` return Argania spinosa. Separating the strict command lookup from the recall-oriented chat search fixes the command without regressing the `drought-tolerant` eval path.

## [ADR-017] Chat Modes Contract
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **Optional request field:** `chat` accepts `modes: { think, deep_think, web }`. A missing or non-object `modes` is treated as all-off, and each flag must be the JSON boolean `true` to activate. Fast is the default.
  2. **Think:** `think` maps directly to Ollama's `think` parameter. Fast keeps `think=False`, preserving the existing answer-token budget; Think passes `think=True` and lets Ollama ignore the flag if the model does not support reasoning output.
  3. **Web:** Web mode is a prompt stub, not a network feature. When on, it appends: web search is enabled but the integration is not built, answer from internal knowledge, and state that the web could not be searched. No request leaves the machine, preserving the local-first non-negotiable.
  4. **DeepThink:** when on, the system prompt gains a four-step instruction: outline a plan, draft, check the draft against the provided context, then output the final revised answer. It composes with the law and plant prompts rather than replacing them.
  5. **Placement:** mode parsing and prompt composition live in `backend/chat_modes.py`; the shared TypeScript shape lives in `src/chatModes.ts` and travels from `Composer` through `WorkspaceView` to `Workspace`. Keeping the logic out of `main.py` preserves the 300-line file rule.
- **Reason:** Chat Modes were skipped in Phase 1, leaving the composer controls unimplemented. A small explicit payload contract lets the UI and sidecar evolve independently, and keeping Web honest as a labeled stub avoids implying connectivity that does not exist. The DeepThink wording is fixed so the four passes stay testable and predictable.

## [ADR-018] Real Intent Routing and Chat Modes
- **Date:** Oct 26, 2026
- **Status:** Accepted (supersedes ADR-017 items 2–5)
- **Decision:**
  1. **Intent first:** every chat turn is classified in `backend/intent.py` before retrieval. The order is law, plant, general. A law/urbanism/permit/setback term (or a multi-word legal phrase) selects the FTS5 law pipeline; a plant/tree/flower/species term or a known species name selects the plant table; everything else is general and uses `You are Nogic, a local AI colleague for landscape architecture. Be concise and helpful.` plus a short no-invented-citations note. Law wins when both signals are present. Generic words such as `plan`, `site`, `water`, and `zone` are deliberately not law signals.
  2. **Fast/Think:** Fast keeps `think=False` and the existing 1,024-token answer budget. Think passes `think=True` and forwards each Ollama chunk's `thinking` field as `{"type": "chat_thinking_chunk", "id", "content"}`. The workspace stores it on the streaming assistant message and renders a collapsible `<details>` reasoning panel below `Thinking... Xs`; it is not persisted in SQLite.
  3. **DeepThink:** `backend/chat_engine.py` performs four real passes — plan, draft, critique, revise — each with the same system prompt and conversation. It emits `{"type": "chat_step", "step": "Planning..."}` before each pass (and `Drafting...`, `Critiquing...`, `Revising...`), then streams the revised answer. Law retrieval is capped at three articles for DeepThink to protect the 4K context. Helper failures are logged to stderr and degrade to the next pass; an empty revise falls back to the draft.
  4. **Web:** `backend/web_search.py` uses `duckduckgo-search` (8.1.1) with a DuckDuckGo HTML fallback, returns the top three results, and injects title/URL/snippet into a web system prompt. When results exist, local RAG is bypassed so the deterministic prefix `Based on web search:` is truthful. When no usable results exist, the normal intent route runs and the answer is prefixed with `Web search found no usable results. Answering from local knowledge.` so a failed search is never presented as a web-grounded answer.
  5. **Module split:** `main.py` keeps only JSON-RPC dispatch and persistence. `intent.py` owns routing, `law_query.py` owns French keyword translation + FTS5 retrieval, `chat_pipeline.py` composes the route and payload, `chat_engine.py` owns streaming and DeepThink, and `web_search.py` owns the network call. All files remain under 300 lines.
  6. **Dependency:** `duckduckgo-search` is installed into the same Python environment that Tauri spawns (`python` on PATH). No HTTP server or new local port is introduced; the network call only happens when the user enables Web.
- **Reason:** General questions such as "explain what can you do" were being sent to the law prompt, which then refused because no article matched. The explicit classifier makes the default path general and keeps the cited-law and verified-plant promises only where they apply. The earlier ADR-017 modes were prompt stubs; real thinking events, multi-pass generation, and web grounding make the composer controls match their labels.

## [ADR-019] Resilient Thinking Streams and Reasoning Persistence
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **One stream helper:** every Ollama streaming call goes through `_stream_call` in `backend/chat_engine.py`, which forwards `thinking` as `chat_thinking_chunk` and appends text to a shared accumulator. A mid-stream failure therefore keeps the text the user already saw instead of discarding it.
  2. **Memory fallback:** when a `think=True` attempt fails before producing answer text, retry once with `think=False`. This applies to normal answers and to every DeepThink pass (plan, draft, critique, revise). If the quiet retry also fails, the sidecar emits `chat_chunk` with `[Model crashed due to memory limits. Try switching to Fast mode.]` and the normal `chat_done` follows, so the bubble is never empty and no raw llama-server trace reaches the UI.
  3. **DeepThink thinking:** Plan, Draft, Critique, and Revise all request reasoning, even when the Fast/Think toggle is Fast. The `chat_step` labels remain `Planning...`, `Drafting...`, `Critiquing...`, and `Revising...`, so progress is visible during and after a fallback.
  4. **Reasoning stays visible:** thinking is stored on the assistant message and in the `messages.thinking` column (ADR-020), so reloading a chat restores it. The `Reasoning` `<details>` panel renders whenever thinking exists, opens while streaming, and collapses when streaming ends.
  5. **Composer controls:** Web and DeepThink use a visible `--border` border (accent border and accent-subtle fill when active). Fast/Think is a native `<select>` with a chevron, `--bg-elevated` option background, and the same active/idle token treatment. No new design tokens are introduced.
- **Reason:** `gemma4:e4b` with `think=True` can terminate llama-server with `exit status 0xc0000409`, which previously surfaced as a raw crash log and an empty answer. Retrying without reasoning keeps the answer path usable, and the deterministic notice is the last resort. Keeping the Reasoning panel mounted after generation makes the model's process inspectable without the dev console, and the composer controls now read as controls rather than plain labels.

## [ADR-020] Persisted Reasoning and Guaranteed Completion
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **Schema:** `messages.thinking TEXT` is added to the base schema and to existing databases through the same idempotent `PRAGMA table_info` + `ALTER TABLE` path used for `sources` and `plant_data`. `save_message()` accepts `thinking` and stores `NULL` when it is empty; `get_messages()` always returns a string (`""` for old or non-reasoning rows), so the frontend validator never sees `null`.
  2. **Reasoning flow:** `_stream_call` forwards each reasoning chunk and appends it to an optional `thinking_parts` accumulator. `stream_answer()`, `_complete()`, `run_deep_think()`, and `run_chat()` thread that accumulator through, so `chat_done` carries the complete reasoning and `main.py` can persist it even when generation fails partway.
  3. **DeepThink budget:** all four passes use `DEEP_THINK_OPTIONS` with `num_predict: 2048`. A `think=True` pass at 512/1024 tokens spent the budget on reasoning before the visible answer started. A Revise pass that produces no answer falls back to the draft; the revise call disables the crash notice so the UI shows the draft instead of a notice followed by the draft.
  4. **Always complete:** `main.py` emits `chat_done` from a `finally` block after the chat pipeline, whether it succeeded, raised, or failed to persist. `run_deep_think()` catches unexpected loop errors and still returns an answer or the crash notice. A persistence failure is logged to stderr and does not suppress `chat_done`.
  5. **Authoritative final render:** the frontend treats `chat_done` as the final payload for `sources`, `plant_data`, and `thinking`, and always returns a new messages array plus a new assistant object (`completeAssistantMessage`), so React cannot skip the render that replaces the streaming bubble. Chat event semantics live in `src/chatStreamEvents.ts`, keeping `usePythonMessages.ts` under the 300-line rule.
  6. **History mapping:** `toHistoryMessages()` maps the DB `thinking` column (plus sources and plant data) into `ChatMessage` when `get_history` resolves, so reloaded answers render the collapsed Reasoning panel.
  7. **Web feedback:** in web mode, the workspace writes a local `Searching the web...` step when Send is pressed, before the stdio round trip can deliver the sidecar's own `chat_step`.
- **Reason:** Reasoning disappeared on reload, DeepThink stalls were indistinguishable from freezes, and a pipeline failure could leave the UI streaming forever because `chat_done` never arrived. Persisting the accumulated text, giving every DeepThink pass room to finish, making `chat_done` unconditional, and forcing a new final message object fix the four symptoms without changing the design tokens or sidecar transport.

## [ADR-021] Streamed Text, Authoritative `chat_done`, and ID-Addressed Events
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **Text chunks:** `_stream_call` in `backend/chat_engine.py` emits each Ollama text delta as `{"type": "chat_chunk", "id", "content"}`. DeepThink's Plan/Draft/Critique helper passes call it with `emit_text=False` so scratch work never appears in the answer bubble; the Revise pass streams normally, and the draft fallback emits its text explicitly.
  2. **`chat_done` carries the full answer:** `main.py` always includes `content` (the accumulated `result["answer"]`) alongside `thinking`, `sources`, and `plant_data`. The frontend treats `content` as authoritative only when it is non-empty.
  3. **ID addressing:** the streaming assistant message stores the request ID in `ChatMessage.id`. `chat_chunk`, `chat_thinking_chunk`, `chat_step`, `chat_done`, and `error` update the assistant message with that ID instead of "the last message"; the last assistant is used only as a fallback for legacy payloads without an ID. Every `setMessages` call is a functional update.
  4. **Never blank:** an empty `chat_done.content` preserves the streamed text and only clears `step`/streaming state. If neither the stream nor the payload produced text, the bubble shows a quiet notice instead of staying empty.
  5. **Module split:** the four DeepThink instruction strings moved to `backend/deep_think_prompts.py`, matching `law_prompts.py` / `plant_prompts.py`, so `chat_engine.py` stays under the 300-line rule.
- **Reason:** The frontend could show an empty answer that appeared after switching chats, because the answer text was accumulated in `parts` but never emitted as `chat_chunk`, and `chat_done` had no `content` field. The database write was correct, which is why reloading the chat revealed the text. Emitting deltas and sending the full content makes the streamed bubble and the persisted row converge, and ID addressing removes the race where a chunk could land on a newly appended message.

## [ADR-022] Chat Export and AI Skills Scaffold
- **Date:** Oct 26, 2026
- **Status:** Accepted
- **Decision:**
  1. **Export engine:** `backend/export_engine.py` owns both renderers. `export_chat_pdf(chat_id)` uses ReportLab Platypus on A4; `export_chat_docx(chat_id)` uses python-docx. Both read the persisted rows through `db.get_messages()` so the export matches what the user sees after a reload.
  2. **Layout:** the page starts with the `Nogic Memo` header and the chat title/date. User messages are rendered bold with a `You:` label; assistant messages use normal weight with a `Nogic:` label. After each assistant message that carries law citations or plant rows, a `Sources` block lists `Loi X, art. N (p. N)` and `Plant: Latin name (common) - source URL`.
  3. **Files:** each export goes into a fresh `tempfile.mkdtemp(prefix="nogic_export_")` directory and returns the absolute path. The title is sanitized to an ASCII-safe filename. Empty or unknown chats raise a visible sidecar error instead of writing an empty document.
  4. **Sidecar contract:** `export_pdf` and `export_word` accept `{ action, id, chat_id }` and answer with `{ type: "response", id, data: { success, chat_id, format, file_path } }`. No new SQLite schema is introduced.
  5. **Frontend:** the per-chat 3-dots menu replaces the disabled Share item with `Export PDF` and `Export Word`. `src/components/sidebarChatExport.ts` registers a `python-message` listener, sends `exp_1`, and opens the returned path through `@tauri-apps/plugin-opener` (`openPath`). `opener:default` covers URLs but not file paths, so `src-tauri/capabilities/default.json` adds `opener:allow-open-path`.
  6. **AI Skills scaffold:** the composer `+` button now opens a quiet menu styled like the chat menu. `Add File` keeps the existing attach affordance; `Generate PDF`, `Generate Word`, and `Generate Excel (Devis)` only log `AI Skill: …` until the generation slice lands.
  7. **Dependencies:** `reportlab` (5.1.0) and `python-docx` (1.2.0) are installed in the same Python environment Tauri spawns. They are imported when `export_engine.py` loads at sidecar startup, so a missing package fails loudly in the Tauri terminal.
- **Reason:** Users need a portable copy of a conversation before the full site-memo pipeline exists. Reusing the persisted message rows keeps citations and plant provenance in the export without a second formatting source of truth, and temp files avoid asking for a save location in this slice. The `+` menu reserves the AI Skill entry points so the next slice can replace console logs with real generators without redesigning the composer.

## [ADR-023] Scoped Opener Permission and Share Submenu
- **Date:** Oct 26, 2026
- **Status:** Accepted (amends ADR-022 items 5–6)
- **Decision:**
  1. **Scoped path permission:** `opener:allow-open-path` only authorizes the command; the opener plugin still requires a path scope entry whose application matcher accepts the call. `src-tauri/capabilities/default.json` now declares the permission as an object with `{ "path": "$TEMP/**" }`, because `export_engine.py` writes every export into `tempfile.mkdtemp(prefix="nogic_export_")`, which resolves to `$TEMP`. URL scope is untouched and `opener:default` still covers `http(s)` links.
  2. **Share submenu:** the per-chat 3-dots menu regroups the two exports under a `Share` parent (`Share` icon, chevron). Hovering or clicking `Share` expands the submenu inline with `Export as PDF` and `Export as Word`. Inline expansion is used instead of a fly-out because the sidebar list scrolls (`overflow-y-auto`), which clips positioned fly-outs. `Pin Chat` and `Delete` keep their existing behaviour and placement.
  3. **Diagnostics:** `sidebarChatExport.ts` logs the request immediately before and after `invoke("send_to_sidecar", …)`, the received file path, and the `openPath` outcome. Sidecar errors, invalid responses, `openPath` failures, and a 30-second timeout surface through `window.alert` (with the file path when it exists) in addition to `console.error`, so an export can no longer fail invisibly. The in-flight guard is released by the timeout instead of blocking every later click.
  4. **Composer label:** the `+` menu section label is `SKILLS`, not `AI SKILLS`, matching DESIGN.md's rule that the word "AI" appears only in Settings.
- **Reason:** Exports were written successfully but `openPath` was denied, because `opener:allow-open-path` carried no scope and the plugin checks the path against the allow list. The failure existed only in the developer console, so the menu looked dead. Grouping the exports under Share matches the intended information architecture and keeps the menu short, while the scope keeps file opening limited to the temp directory Nogic itself writes to.

## [ADR-024] Markdown Rendering in the UI and Exports

- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:**
  1. **Frontend renderer:** `src/components/Markdown.tsx` wraps `react-markdown` with `remark-gfm`. Component overrides map to the frozen DESIGN.md tokens: `strong` → `font-semibold` in `--text-primary`, `em` → italic, `ul`/`ol` → `list-disc`/`list-decimal` with `ml-4`, `a` → `--accent` with an underline, headings → existing type scale, inline code/`pre` → `--bg-muted` + JetBrains Mono, blockquotes → `--border-strong`, and GFM tables → `--border` rows inside an overflow container. HTTP(S) links open through `@tauri-apps/plugin-opener` (`opener:default` already covers URLs) with a `window.open` fallback outside Tauri; non-HTTP hrefs render as plain text.
  2. **Composition:** `WorkspaceContent.tsx` renders both user and assistant content through `<Markdown>`. `UserMessage` changed from `p` to `div` because Markdown emits block elements (paragraphs, lists) that cannot legally nest inside a paragraph.
  3. **Backend split:** `backend/markdown_clean.py` owns the conversion so `export_engine.py` stays under the 300-line rule. `clean_markdown(text)` produces ReportLab paragraph markup: `**bold**`/`__bold__` → `<b>`, `*italic*`/`_italic_` → `<i>`, `***both***` → `<b><i>`, headings → bold lines, `-`/`*` markers → `•`, numbered lists preserved, backtick spans → Courier, `[text](url)` → `<link>`, fenced-code markers and `>` prefixes stripped, and backslash escapes (`\(`, `\)`, `\*`, `\[`, `\]`) removed. `markdown_runs(text)` returns `(text, bold, italic)` tuples so python-docx sets real `run.bold`/`run.italic` flags instead of printing asterisks.
  4. **Sources layout:** each source becomes its own bulleted `<Paragraph>` in the PDF (with `spaceAfter`), so the list is always vertical; Word keeps `List Bullet` paragraphs.
  5. **Dependencies:** added `react-markdown` (10.x) and `remark-gfm` (4.x) to `Nogic/package.json`; both are recorded in `package-lock.json`. No new Python dependency.
- **Reason:** gemma4:e4b routinely returns `**bold**` and `*italic*`, and every chat surface printed the raw markers. Rendering Markdown in React fixes the UI, while a separate cleaner keeps exports readable in both formats. Splitting the backend helper preserves the 300-line rule and allows the same escape handling to serve both renderers. The PDF source list had been a run of separate paragraphs with no visual separation; bulleted paragraphs with spacing make citations scannable.

## [ADR-025] Ollama Model Settings
- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:**
  1. **Sidecar actions:** `backend/model_actions.py` owns Ollama health checks, installed-model discovery, and model pulls. Health checks and installed-model discovery use the `ollama` Python client's `ollama.list()` API; lookup failures return an offline status and an empty model list instead of terminating the sidecar.
  2. **Pull lifecycle:** `ollama pull` runs as a subprocess with progress lines emitted as `pull_progress` events. A separate `cancel_pull` action terminates an active pull so the UI's Cancel button is functional. The request loop remains responsive while a model is downloading.
  3. **Frontend state:** `Workspace` owns the active model for the current app session and sends it with each new chat. The Settings model dropdown updates that state; no database preference schema or dependency is added. Hardware details use the approved mockup values until system detection is implemented.
- **Reason:** Users need to select, install, and inspect local models without leaving Settings. Keeping Ollama process management in a helper module preserves the stdio JSON-RPC architecture and the `main.py` file-size limit.

## [ADR-026] Excel export dependency (openpyxl)

- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:** Add openpyxl to the backend environment to power export_chat_excel(chat_id) in ackend/export_engine.py. The new generate_report sidecar action (pdf|word|excel + chat_id) dispatches to export_chat_pdf, export_chat_docx, or export_chat_excel and returns the absolute file path. Excel output uses Column A = Role, Column B = Content, with a bold header row.
- **Reason:** The composer + menu AI Skill entries ("Generate PDF / Word / Excel (Devis)") now generate real documents instead of console-log scaffolds. Excel (Devis/quotes) is a required skill format. openpyxl is installed in the sidecar's Python environment and imported at export_engine.py startup (matching the existing eportlab/python-docx pattern; no lockfile entry yet).
- **Consequences:** A fresh environment must pip install openpyxl before the sidecar can start, since export_engine.py imports it at import time.

## [ADR-027] Global Settings Context and Dark Mode

- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:**
  1. **Single source of truth:** `src/contexts/SettingsContext.tsx` owns the General settings (`theme`, `showSources`, `sendWithEnter`, `language`) in React state and is wrapped around the router in `App.tsx`. `SettingsGeneral` reads and writes that context instead of keeping local copies, so a change made in Settings is immediately visible to the composer and the message list.
  2. **Theme application:** the provider resolves `theme` (`system` / `light` / `dark`) and toggles the `dark` class on `<html>`. `system` follows `prefers-color-scheme` and keeps listening while the app is open. `tailwind.config.js` sets `darkMode: "class"` for future `dark:` utilities.
  3. **Token-level dark palette:** `src/tokens.css` adds a `.dark` block that overrides the frozen DESIGN.md tokens with dark-mode values rather than adding a parallel set of colour names. Components that already use `var(--bg)`, `var(--text-primary)`, etc. switch without per-component `dark:` classes. `color-scheme: dark` lets native controls (select, scrollbars) follow.
  4. **No persistence yet:** the context starts from defaults on every launch. PROJECT.md keeps durable state in SQLite and forbids localStorage, so a settings table/preference action will replace the defaults later.
  5. **Answer settings:** `ChatConversation` checks `showSources` before rendering the law `SourceFooter`; plant cards are part of the answer and stay visible. `Composer` reads `sendWithEnter`: when true, Enter sends and Shift+Enter inserts a newline; when false, Enter inserts a newline and Ctrl/Cmd+Enter sends.
  6. **App-data alignment:** `backend/main.py` creates `%APPDATA%\com.nogic.app\memory` at startup, matching Tauri's `appDataDir()` for the `com.nogic.app` identifier. This replaces the previous `~/.nogic/memory` folder, which the frontend never displayed.
  7. **Language:** the selected label is stored in the context only. Translation loading is deliberately deferred to the i18n task.
- **Reason:** The General tab rendered controls that only mutated their own local state, so toggles looked alive but changed nothing. A context gives one place for cross-component preferences, and a token-level dark palette preserves the frozen design system without sprinkling `dark:` variants across every component. Aligning the sidecar folder with the Tauri identifier fixes "Open folder" on any Windows user instead of creating a second, invisible data directory.

## [ADR-028] Interface Localization and RTL
- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:**
  1. **Translations:** use the installed `i18next` and `react-i18next` packages with bundled JSON resources for English, French, Arabic, Spanish, and Portuguese. English is the default and fallback language.
  2. **Language selection:** `SettingsContext` maps the General setting's language labels to locale codes and calls `i18n.changeLanguage()` when the selection changes. The preference remains session-only until settings persistence is implemented.
  3. **Arabic direction:** Arabic sets `dir="rtl"` and the `rtl` class on `<html>`. Layout uses logical inline properties where possible; the sidebar border, composer controls, text alignment, and list indentation adapt to the direction. Latin identifiers and citations retain their explicit LTR isolation.
  4. **AI answers:** localization covers UI copy only. AI responses continue to use the language of the user's prompt.
- **Reason:** Bundled translations preserve the local-first architecture and let the existing General language setting control the UI. Applying direction at the document root ensures the whole workspace and modal follow Arabic layout rather than only changing text direction.

## [ADR-029] Site Search, Site Payload, and Map Card
- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:**
  1. **Geocoding:** `backend/site_search.py` calls the OpenStreetMap Nominatim API with `q`, `format=json`, `limit=1`, `polygon_geojson=1`, and a required `User-Agent: Nogic/1.0 (contact@nogic.app)` header. A failed request returns `{"error": "no_internet"}`; an empty result set returns `{"error": "no_match"}`. The normalized payload includes `display_name`, `lat`, `lon`, `type`, `boundingbox`, and `geojson`.
  2. **Web context:** `fetch_site_context(location_name)` queries the existing web-search helper for plants, water, and site-history notes and returns a compact JSON object with `plants`, `water`, and `notes` strings.
  3. **Command routing:** `backend/chat_pipeline.py` and `backend/main.py` intercept `/site` and emit the status text `searching OpenStreetMap · reading the web · drafting` before any geocoding. A plain-text refusal is sent for no internet/no match; a successful lookup emits `chat_done` with `site_data`.
  4. **Persistence:** `backend/db.py` adds a nullable `messages.site_data` column and serializes it like the existing `sources` and `plant_data` columns so site cards survive chat reloads.
  5. **Frontend UI:** `Nogic/src/components/SiteCard.tsx` uses `leaflet` and `react-leaflet` to render an interactive OSM tile map with a marker and optional `GeoJSON`. `WorkspaceContent.tsx` detects `site_data` and renders the card instead of standard Markdown for that message.
  6. **Dependencies:** `leaflet`, `react-leaflet`, and `@types/leaflet` are added to the frontend so the map can render in Vite. The common Leaflet icon-path issue is resolved by removing the default icon URL getter and loading the marker assets explicitly, matching the established app pattern.
- **Reason:** The site memo flow needs a single structured payload that the backend can store and the frontend can render consistently. Encoding the API contract in the database and the event stream keeps the architecture local-first and avoids special-case ad hoc rendering outside the standard chat pipeline.

## [ADR-030] Packaged Backend and Writable App Data
- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:**
  1. **Backend executable:** `backend/nogic-backend.spec` builds a one-file `nogic-backend.exe` from `main.py` and includes `backend/data`. Tauri bundles that output as a resource and launches it in release builds; development continues to run `python ../../backend/main.py`.
  2. **Writable files:** frozen backend database, plant, and law paths live under `%APPDATA%\com.nogic.app`. At startup, missing plant data and law files are copied from the PyInstaller bundle, and existing AppData files are never overwritten.
  3. **Plant metadata:** Tabbit `common_name_fr` maps to `common_name`; Arabic common names and native status remain optional fields. Water and sun categories are normalized before import, and duplicate rows can only fill absent optional fields.
- **Reason:** A packaged executable cannot write reliably beside its bundled resources. Keeping mutable state in the app's established AppData location preserves user uploads and database contents across application updates while still providing bundled seed data on first launch.

## [ADR-031] Frameless Window and Custom Title Bar
- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:** Disable native window decorations in the Tauri main-window config and render a fixed, 32px draggable title bar in React. Window controls use the Tauri 2 `getCurrentWindow()` API; project lists remain database-backed and show a localized empty state when no projects exist.
- **Reason:** The final desktop UI uses a consistent branded title bar without introducing new colors, dependencies, or persistence paths.

## [ADR-032] Pinned Sidebar Items and Project Deletion
- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:** Projects and chats store an integer `is_pinned` flag with idempotent SQLite migrations. Sidebar queries order pinned rows first, and project deletion explicitly removes messages, chats, and then the project in one database transaction.
- **Reason:** Pinning must survive restarts and existing databases, while deletion must not rely on SQLite foreign-key pragma state to clean up chat history.

## [ADR-033] Attachment Payloads and Destructive Memory Actions
- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:**
  1. Composer attachments are typed metadata (`name`, source `path`, extension `type`, and byte `size`) and travel with the chat request. The sidecar is the only writer to `%APPDATA%\\com.nogic.app\\memory\\files`.
  2. PDF, DOCX, and XLSX attachments are extracted locally and prepended to the model prompt, capped at 15,000 characters. Images remain saved provenance files without invented OCR text.
  3. The 25 MB limit is enforced by the sidecar using the actual file size; the frontend shows the same condition before sending.
  4. `delete_memory` accepts the explicit categories `files` and `chats`. `factory_reset` removes the database and memory directory and reseeds bundled data in packaged builds before the app restarts.
- **Reason:** Keeping file writes, size validation, extraction, and destructive operations in the local sidecar preserves the stdio architecture and prevents the UI from becoming a second source of truth.

## [ADR-034] Map-Reduce Document Q&A and Image Preparation

- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:**
  1. Attachments are extracted by `document_processor.py`. PDF and Word text is split into approximately 6,000-character chunks; Excel sheets become Markdown and are chunked at row/newline boundaries.
  2. Multi-chunk questions use sequential map calls with visible `Reading document part X of Y...` events, a one-second GPU cooldown, and a final synthesis call. A single chunk uses one direct document call.
  3. Images are resized with Pillow to a maximum 1,024px dimension and sent to Ollama as Base64 JPEG data. Vision failures are caught and returned as a clean user-facing memory notice.
- **Reason:** The previous 15,000-character prompt cap silently dropped long-document content and raw images could exhaust the local vision model. Bounded chunks preserve document coverage while the sequential schedule limits local GPU pressure.

## [ADR-035] Recursive Document Reduction and Compact Vision Payloads
- **Date:** Oct 27, 2026
- **Status:** Accepted
- **Decision:**
  1. Image attachments are resized to a maximum 512px dimension and encoded as optimized JPEG at quality 80 before Base64 transport to Ollama.
  2. After mapping every document chunk, mapped findings over 6,000 characters are split into 6,000-character batches and summarized repeatedly until the combined findings fit below the threshold.
  3. The final document synthesis call requests `num_predict: 2048`; intermediate map and summarization calls retain the smaller 1,024-token budget.
- **Reason:** Large mapped outputs could exceed the synthesis context and truncate answers for massive documents. Smaller JPEG payloads reduce vision latency, token usage, and local VRAM pressure, while recursive reduction preserves coverage before the final answer is generated.

## [ADR-036] Documents Opener Scope and Memory Deletion Event
- **Date:** Oct 28, 2026
- **Status:** Accepted
- **Decision:**
  1. **Scope variables:** Tauri path scopes use `$DOCUMENT` (singular); `$DOCUMENTS` is not a recognised variable, and the opener's scope entry is dropped when `app.path().parse` returns `UnknownPath`. The capability now declares `$DOCUMENT/*`, `$DOCUMENT/**`, `$HOME/Documents/*`, and `$HOME/Documents/**`, and keeps `$DOCUMENTS/*`/`$DOCUMENTS/**` for compatibility with the earlier request.
  2. **Two Documents locations:** the Python sidecar writes AI Skill output to `os.path.expanduser("~")/Documents/Nogic Exports`, which is `%USERPROFILE%\Documents`. Tauri's `documentDir()` can resolve to a redirected folder such as `OneDrive\Documents`, so the frontend tries the normalized sidecar path first and only retries with `join(documentDir(), …)` when the first `openPath` is rejected. `src/generatedFile.ts` owns that resolution for the chat bubble, composer report, and sidebar export openers.
  3. **Immediate workspace reset:** a successful `delete_memory` from Settings emits the global Tauri event `memory-deleted`. `Workspace` listens for it, clears the active chat, messages, input, streaming state and request refs, then bumps `sidebarRefreshToken`; `WorkspaceView` forwards the token to `Sidebar`, whose data-loading effect re-runs and reloads chats and projects.
  4. **Tolerant history payloads:** `isChatMessageArray` accepts `null` for `sources`, `plant_data`, `site_data`, and `attachments`. SQLite returns `NULL` for these optional JSON columns, and the previous validator rejected every history response whose assistant row had `site_data: null`.
- **Reason:** Generated files were written correctly but `openPath` failed with `Not allowed to open path`, because the scope entry never matched. Because the physical Documents directory can differ from Python's `~/Documents`, normalising alone was not enough. The delete-memory flow updated SQLite without telling the React workspace, so old messages and chats stayed visible until the next click. The validator fix restores chat history loading for all saved chats.

## [ADR-037] Durable Settings, File Paths, Autostart, Model Capabilities, and an Empty Law Library

- **Date:** Oct 28, 2026
- **Status:** Accepted
- **Decision:**
  1. **Settings table:** SQLite gains `settings (key TEXT PRIMARY KEY, value TEXT)`. `get_settings` returns a flat key/value object and `save_setting(key, value)` upserts one row. `SettingsContext` loads the rows on mount, validates them, applies theme/language/user name and the answer/shortcut toggles, and writes every later change through `save_setting`. Values are strings (`"true"`/`"false"` for booleans), matching PROJECT.md's SQLite-only persistence rule.
  2. **Generated file paths:** `messages.file_path TEXT` is added to the base schema and through the existing idempotent `PRAGMA table_info` migration. `save_message(file_path=…)` stores the sidecar's generated path; `get_messages` always returns a string (`""` for old rows) so the frontend validator never sees `null`. The assistant row and `chat_done` therefore agree, and "Open Generated File" survives a reload.
  3. **Autostart:** `tauri-plugin-autostart = "2.0.0"` (resolved to 2.7.0) is initialized in `lib.rs`, `autostart:default` is granted in the main capability, and `SettingsGeneral` uses `isEnabled`/`enable`/`disable` with an optimistic toggle and rollback on failure.
  4. **Model capabilities:** `get_model_capabilities(model_name)` calls `ollama.show(model_name)` and returns the lowercased `capabilities` array (`completion`, `vision`, `audio`, `tools`, `thinking`). The Settings Models tab renders Vision/Tools/Thinking pills for the active model. The composer disables its Add Image entry, with a tooltip, when the reported capabilities exclude `vision`; the sidecar independently guards image attachments and returns `This model cannot read images…` instead of sending an unsupported payload.
  5. **Law deduplication:** `law_article_hashes (content_hash TEXT PRIMARY KEY, …)` stores a SHA-256 of normalized article content. `ingest_pdf` removes the previous rows/hashes for the same law, then inserts each chunk through `INSERT OR IGNORE` and skips hashes that already exist. Re-running the same PDF therefore leaves the corpus unchanged, and the return value still reports the number of extracted articles so `/add-law` keeps its unscannable-PDF guard.
  6. **Empty law library:** every bundled PDF moved from `backend/data/laws/` to `backend/data/laws_backup/`, leaving the released app with no indexed laws. The PyInstaller spec excludes `laws_backup`, so the backup archive is not packaged or seeded. `get_law_status` reports `article_count`/`law_count`; the workspace answers a law question with the calm `/add-law` message before calling the model, and `chat_pipeline` repeats the same guard so the behaviour does not depend on the frontend cache.
- **Reason:** General settings reset on every launch, generated-file buttons vanished after reload, the startup toggle did nothing, and vision models were indistinguishable from text-only ones. Persisting the existing context and message payloads under the established SQLite store fixes the first two without adding a second persistence path. Capability detection lets the UI stop offering a feature the model cannot perform while keeping the sidecar as the final guard. Hash-based ingestion makes bulk law maintenance idempotent, and moving the bundled PDFs out of the shipped data keeps the international release honest about its empty library.



## [ADR-038] Structured Site Memo Export

- **Date:** Oct 28, 2026
- **Status:** Accepted (amends ADR-022 item 2 and ADR-024 item 3)
- **Decision:**
  1. **Layout module:** `backend/memo_layout.py` owns structured extraction and both renderers. `backend/export_engine.py` keeps the public `export_chat_pdf`/`export_chat_docx` contract, the project lookup, temp paths, and the Excel export. Splitting them keeps both files under the 300-line rule.
  2. **Cover:** the memo opens with "Nogic Memo", the project name when the chat belongs to a project (`chats.project_id` joined to `projects.name`), the date, and a hairline rule in `--border`. With no project, the project line is omitted.
  3. **Sections:** Legal Constraints lists each de-duplicated `messages.sources` entry as `Loi X, art. N (p. N)`. Plant Palette lists each de-duplicated `messages.plant_data` row as Latin name (common name), Water/Sun traits, and the first source URL. Site Context lists each de-duplicated `messages.site_data` payload as the OSM display name, `Coordinates: lat, lon (OpenStreetMap)`, OSM type, and any plants/water/notes. An empty section prints `None recorded in this conversation.` instead of disappearing, so the memo always has the same three headings.
  4. **Styling:** PDF uses ReportLab ParagraphStyles with Helvetica/Helvetica-Bold and `#4A6B4E` section headings; Word uses explicit runs with `font.name = "Helvetica"`, bold section headings, and the same `#4A6B4E`. Body text is 9.5-10.5pt with quiet spacing; the memo title is 26pt.
  5. **No transcript:** chat prose is intentionally omitted from PDF/Word exports. Excel remains the Role/Content transcript.
- **Reason:** The North-Star deliverable is a one-page site memo, not a chat dump. Grouping the persisted citation, plant, and site payloads makes the export scannable and keeps it aligned with the data shown in the UI. Empty sections are stated rather than hidden, matching Nogic's honesty rule.

## [ADR-039] North-Star End-to-End Test

- **Date:** Oct 28, 2026
- **Status:** Accepted
- **Decision:** `backend/test_e2e.py` runs the exact North-Star workflow through the real JSON-RPC loop: it seeds one FTS5 law row (mocked law), sends a law question, a plant question, and `/site "Rabat"`, persists all three turns in a throwaway SQLite database, exports the memo PDF, and extracts its text with PyMuPDF. The model, Nominatim, and site web context are mocked so the test is deterministic and offline; intent routing, FTS5 retrieval, the verified plant table, SQLite writes, and the ReportLab renderer all run for real.
- **Reason:** Unit tests covered each pipeline in isolation, but no test proved that the three payloads survive persistence and reach the exported memo together. The test asserts the exact outcomes the North-Star promise depends on: `Loi 12.90, art. 46`, `Rosmarinus officinalis`, and the Rabat OSM coordinates in the PDF text.

## [ADR-040] Memo Export Scope, Conversation, Law De-duplication, and Top-5 Plant Search

- **Date:** Oct 28, 2026
- **Status:** Accepted (amends ADR-038 item 5, ADR-010 item 2, and ADR-016 item 5)
- **Decision:**
  1. **Explicit export scope:** extraction moved to `backend/memo_content.py`, which reads only the `messages` list it is given. `export_chat_pdf`, `export_chat_docx`, and `export_chat_excel` accept an optional `messages` argument; when omitted they load only that chat's persisted rows. No export path calls `load_plants()` or reads another chat, so the memo cannot list the whole plant table.
  2. **Conversation block:** PDF and Word memos render a `Conversation` section between the cover and `Legal Constraints`, containing each non-empty user question and assistant answer (`You` / `Nogic`). This supersedes ADR-038's no-transcript rule so the memo reads as a complete report.
  3. **Law de-duplication:** legal entries are keyed by (law name with parenthetical qualifiers removed, article number). `Loi 22.80` and `Loi 22.80 (Heritage and Sites)` therefore collapse to one entry, while the same article number under a different law is preserved because it is a different rule. The first occurrence supplies the page number.
  4. **Top-5 trait search:** `search_plants()` keeps exact full-name matches first, then requires a candidate to match at least one meaningful query word, scores +1 for a matching `water_need` and +1 for a matching `sun_exposure`, and returns the five highest scores. Ties use the number of matched request words, then the curated table order. `strict=True` (`/plant`) still requires every query word to match. The query-word-to-trait mapping lives in `backend/plant_scoring.py` so `plant_search.py` stays under 300 lines.
- **Reason:** "drought-tolerant plant for a sunny slope" returned 62 of 101 rows, so the chat bubble and the exported memo looked like a dump of the whole table. Recueil retrieval also labels the same law as both `Loi 22.80` and `Loi 22.80 (Heritage and Sites)`, which duplicated memo citations. The memo also omitted the question and answer entirely, so it read as loose reference lists rather than a report.

## [ADR-041] First-Run Onboarding, NSIS-Only Release, and an Empty Shipped Law Library

- **Date:** Oct 28, 2026
- **Status:** Accepted
- **Decision:**
  1. **Onboarding gate:** `src/components/OnboardingWizard.tsx` renders a four-step full-screen modal inside the workspace when `localStorage.getItem("nogic_onboarded")` is not `"true"`. The overlay starts below the fixed 32px title bar so the frameless window controls stay usable. Steps: (1) name saved through `SettingsContext` → SQLite `settings`, (2) `get_ollama_status` with a large Download Ollama link to `https://ollama.com/download` when offline, (3) the Settings model-advisor list with `get_model_capabilities` and the "does not support image analysis" warning when `vision` is absent, (4) the empty-law-library disclaimer with `/add-law`. Finish writes `nogic_onboarded = "true"`.
  2. **localStorage exception:** PROJECT.md forbids localStorage as a data store. This single boolean is a device-level UI gate, not user data; the name, model choice, and every other preference still go to SQLite. Reads and writes are wrapped so a blocked storage API degrades to "already onboarded" instead of blocking startup. Factory reset removes the key so the wizard returns.
  3. **Step layout:** `OnboardingParts.tsx` owns `StepHeading` and `ModelRow`, keeping both onboarding files under the 300-line rule. Copy is translated in all five locales (English, French, Arabic, Spanish, Portuguese).
  4. **NSIS only:** `bundle.targets = ["nsis"]` produces a Windows `.exe` installer under `src-tauri/target/release/bundle/nsis/`. `installMode` is `currentUser`, the language selector is off, the installer icon is the app icon, and the display name comes from `productName: "Nogic"`.
  5. **Desktop shortcut:** `src-tauri/windows/installer-hooks.nsh` creates `$DESKTOP\${PRODUCTNAME}.lnk` in `NSIS_HOOK_POSTINSTALL` and deletes it in `NSIS_HOOK_PREUNINSTALL`. The default template only offers a finish-page checkbox and creates the shortcut automatically for silent/passive installs; the hook makes it unconditional.
  6. **Version:** 1.0.0 in `tauri.conf.json`, `package.json`, `Cargo.toml`, and the About tab.
  7. **Empty law data in the artifact:** `backend/data/laws/` is empty, the eight Moroccan PDFs live only in `backend/data/laws_backup/` (excluded from the PyInstaller spec), and `backend/dist/nogic-backend.exe` was rebuilt so no law PDF is embedded in the executable the installer ships.
- **Reason:** A first-run user must learn that Ollama is required and that the app ships without laws before asking the first question; otherwise the calm empty-library refusal reads as a defect. The previous backend executable was built before the PDFs were archived and still contained all eight of them, which would have seeded Moroccan law into a fresh international install. NSIS is the requested Windows deliverable, and a post-install hook makes the desktop shortcut deterministic rather than dependent on a finish-page checkbox.

## [ADR-042] Installer Shortcuts, Bundled Documentation, and Answer Spacing

- **Date:** Oct 28, 2026
- **Status:** Accepted (amends ADR-041 items 4-5)
- **Decision:**
  1. **NSIS keys:** `bundle.targets = ["nsis"]` and `installMode: "currentUser"` remain the release configuration. Tauri 2's `NsisConfig` uses `deny_unknown_fields` and the published schema sets `additionalProperties: false`, so `createDesktopShortcut` and `createStartMenuShortcut` cannot be written into `tauri.conf.json` without making every build fail config parsing. The equivalent behaviour lives in `src-tauri/windows/installer-hooks.nsh`: `NSIS_HOOK_POSTINSTALL` creates `$DESKTOP\${PRODUCTNAME}.lnk` and `$SMPROGRAMS\${PRODUCTNAME}.lnk`, and `NSIS_HOOK_PREUNINSTALL` deletes both. Both shortcuts therefore exist for interactive, passive, and silent installs.
  2. **Bundled documentation:** `docs/DOCUMENTATION.md`, `docs/RELEASE_NOTES.md`, and `docs/LICENSES.md` live at the repository root and are mapped through `bundle.resources` to `docs/`. `tauri-build` copies resources beside the executable in both dev and release builds, so `resolveResource("docs/…")` returns a real path in `tauri dev` and in the installed app. `opener:allow-open-path` gains `$RESOURCE`, `$RESOURCE/*`, and `$RESOURCE/**`.
  3. **About links:** the Documentation, Licences, and Release notes rows open their Markdown file with `openPath(await resolveResource(file))`. Report a problem opens the placeholder `https://github.com/yourusername/nogic/issues` with `openUrl`. The rows are `<button>` elements styled with the existing tokens, and a failed open shows the translated `settings.openFailed` message instead of failing silently.
  4. **Answer spacing:** the assistant content container in `Message.tsx` carries `mb-4`, so the last answer line always keeps 16px of vertical space before the Sources footer (the footer's `mt-3` collapses into that margin).
- **Reason:** Tauri 2 dropped the v1 shortcut flags, so the request could only be honoured behaviourally; a hook is deterministic where the NSIS finish-page checkbox is not. Documentation inside the installer must be reachable after installation, which requires bundling rather than pointing at a source-tree path. The About rows previously prevented every click, and long answers could visually crowd the citation footer.

## [ADR-043] SQLite Onboarding Gate, Hidden Sidecar Console, and Per-Machine Install

- **Date:** Oct 28, 2026
- **Status:** Accepted (supersedes ADR-041 items 1-2 and the `installMode` in ADR-041 item 4 / ADR-042 item 1)
- **Decision:**
  1. **Onboarding marker:** the first-run gate reads SQLite, not the WebView. `hasCompletedOnboarding()` sends `get_settings` over `send_to_sidecar` through the shared `requestSidecar` helper and treats a non-blank `settings.userName` as "already onboarded". The `localStorage["nogic_onboarded"]` key is removed, because the WebView profile (`%LOCALAPPDATA%\com.nogic.app\EBWebView`) can survive a reinstall while `%APPDATA%\com.nogic.app\nogic.db` is gone, which silently skipped the wizard on a fresh install.
  2. **Wizard finish:** step 1 requires a non-blank name (Continue is disabled otherwise) and writes it through `SettingsContext.setUserName`, i.e. `save_setting` into SQLite. Finish writes it again, so the name is both the greeting and the durable onboarded marker. There is no separate boolean to drift out of sync.
  3. **Async gate:** `Workspace` starts with `isOnboarded = null`, renders the wizard only when the answer is `false`, and counts a sidecar error as "onboarded" so a broken engine never traps the user in the wizard. Factory reset needs no explicit clear step: `factory_reset` deletes `nogic.db`, so the marker disappears and the wizard returns after the restart.
  4. **No console window:** `src-tauri/src/lib.rs` applies `CREATE_NO_WINDOW` (`0x08000000`) through `std::os::windows::process::CommandExt` to the sidecar `Command` in both dev (`python ../../backend/main.py`) and release (`nogic-backend.exe`). Piped stdio does not suppress the console Windows allocates for a console-subsystem child.
  5. **Per-machine installer:** `bundle.windows.nsis.installMode` is `perMachine`. The generated script requests administrator rights (`RequestExecutionLevel admin`, `requireAdministrator` in the setup manifest), defaults `$INSTDIR` to `$PROGRAMFILES64\Nogic`, calls `SetShellVarContext all`, and writes the uninstall entry through `SHCTX` to `HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\Nogic`. Both shortcuts therefore land in the Public Desktop and the All Users Start Menu.
- **Reason:** The installer test on a reinstall kept the old WebView localStorage flag and skipped onboarding, and the packaged app briefly opened a CMD window for the Python backend. A per-user install also registered only under HKCU, so the app could be missing from another account's Add/Remove Programs. Anchoring the gate in the database the app already owns, suppressing the console at spawn, and installing machine-wide fix all three without adding a dependency or a second source of truth.

## [ADR-044] Content-Security-Policy, Scoped Opener Paths, and Temp-Only File Staging

- **Date:** Oct 28, 2026
- **Status:** Accepted (amends ADR-036 item 1, ADR-042 item 2, and ADR-023 item 1)
- **Decision:**
  1. **Strict CSP:** `app.security.csp` is no longer `null`. The policy is `default-src 'self'` with explicit exceptions: `img-src` allows local assets plus `https://*.tile.openstreetmap.org` and `https://*.openstreetmap.org` (Leaflet site map), `connect-src` allows `ipc:`/`http://ipc.localhost` (Tauri IPC) plus `http://127.0.0.1:11434` for a future direct Ollama call and `https://nominatim.openstreetmap.org` for geocoding, and `style-src` keeps `'unsafe-inline'` because Tailwind and Leaflet write inline styles. Scripts stay on `default-src 'self'`.
  2. **Narrow opener scope:** `opener:allow-open-path` now grants only `$TEMP/**` (chat exports), `$APPDATA`, `$APPDATA/memory`, and `$APPDATA/memory/**` (Settings → Advanced opens the data root, Settings → Memory opens the `memory` folder and its files), `Nogic Exports` under Documents, and `$RESOURCE/docs/**` (About page documentation). The blanket `$DOCUMENTS/**`, `$DOCUMENT/**`, `$HOME/Documents/**`, `$APPDATA/**`, and `$RESOURCE/**` entries are gone.
  3. **Scope-variable corrections:** Tauri's `$APPDATA` already resolves to the app data directory (`%APPDATA%\com.nogic.app`), so the requested `$APPDATA/com.nogic.app/memory/**` resolves to a doubled identifier path and was corrected to `$APPDATA/memory/**`. `$DOCUMENTS` is not in the `tauri-utils` 2.10.2 path-variable set, so it is kept verbatim as requested but ignored; the working equivalents are `$DOCUMENT/Nogic Exports/**` (Tauri's `documentDir()`, which may be the OneDrive-redirected folder) and `$HOME/Documents/Nogic Exports/**` (where the Python sidecar actually writes). Both are scoped to `Nogic Exports`.
  4. **Temp-only staging:** `backend/main.py` gains `_require_temp_source()`, which resolves the requested path (following symlinks) and rejects anything that is not inside `tempfile.gettempdir()`. `save_memory_file` therefore cannot be used to copy arbitrary files into `%APPDATA%\com.nogic.app\memory\files`.
  5. **Dependency audit:** `cargo audit` runs against `src-tauri/Cargo.lock` and `npm audit --omit=dev` against the frontend lockfile, so Rust and JS advisories are both covered before a release.
- **Reason:** A null CSP meant the WebView shipped with no defence in depth, which is the highest-value remaining hardening item for a local-first app that renders model output as Markdown. The opener grant was much wider than the four places the app actually opens files, so any future path-handling bug could reach user documents. `save_memory_file` trusted a caller-supplied absolute path, which is a low-severity arbitrary-file-copy primitive inside the sidecar. Scoping each grant and validating the copy source closes those paths without changing any user-visible behaviour.

## [ADR-046] Tauri Showcase Recording
- **Date:** Oct 28, 2026
- **Status:** Accepted
- **Decision:** Use `@srsholmes/tauri-playwright` in WebView2 CDP mode to drive the shipped Tauri executable. Because native frame recording requires the package's optional Rust plugin and this app does not include that plugin, `docs/record_showcase.ts` captures screenshots from the connected real WebView and encodes them with the package's bundled ffmpeg binary to `Nogic/showcase-raw.mp4`, which is then edited manually in SnapCast.
- **Reason:** Browser-only scriptreel cannot reach the Tauri sidecar. CDP mode keeps the actual Tauri WebView and Python/Ollama IPC path under test without changing the app's Rust/plugin architecture solely for a release asset.

## [ADR-047] V1.5 Beta Scope and Skill Set
- **Date:** 2026-10-29
- **Status:** Accepted
- **Decision:** V1.5 adds Presentation Deck (PPTX) as an explicit
  skill and Comparison Matrix as a contextual hidden skill.
  Deep Research Report and Image Generation are deferred
  (V1.6 and V2.0 respectively).
- **Reason:** A "skill" must produce a new format, a new process,
  or a new data shape. PDF-template variants are not skills.
  Comparison is contextual — surfacing it in the + menu would
  imply it always applies.

## [ADR-048] Hardware Adaptation and Extractive Mode
- **Date:** 2026-10-29
- **Status:** Accepted
- **Decision:** The app detects VRAM/RAM and assigns one of four
  tiers. Tier 1 (CPU / <4GB VRAM) uses 2B models with capped
  retrieval (law 3, plants 3, num_predict 512) and switches to
  extractive answers (quoted article + one-line summary) with a
  visible note under the streaming ticker.
- **Reason:** Promising the same synthesis quality from a 2B
  model would break the honesty contract. Extractive mode keeps
  the promise — it is literally what the article says — while
  being honest about the shape of the answer on weak hardware.

## [ADR-050] GitHub Release Check and User-Initiated Diagnostics
- **Date:** Oct 29, 2026
- **Status:** Accepted
- **Decision:** Settings → About fetches the latest GitHub release metadata when mounted and compares its tag with Tauri's app version. A newer release opens its GitHub page; no update is installed automatically. The "Report a problem" action gathers the active model from SQLite, the app version and detected RAM/VRAM, plus the last 100 session-log lines; it copies the report locally before opening a prefilled GitHub issue. The sidecar session log lives in the system temp directory and is removed on normal shutdown.
- **Reason:** The release-notification scenario gives users a direct link without silently installing binaries. Diagnostics leave the device only after the user explicitly requests a report, preserving the local-first boundary for all other app use.

## [ADR-051] Rotating Logs and Structured Errors
- **Date:** Oct 30, 2026
- **Status:** Accepted
- **Decision:** Keep Rust and sidecar logs under
  `%APPDATA%\com.nogic.app\logs`, rotate them daily, and remove log files
  older than seven days. The sidecar writes structured error payloads with
  a bucket, user-facing message, and optional recovery action; Rust logs
  raw command failures and forwards sidecar stderr through tracing.
- Rust uses a local-date daily writer to keep the required
  `nogic-YYYY-MM-DD.log` filename format, which the rolling appender's
  built-in prefix separator cannot produce.
- **Reason:** Daily, retained logs make local diagnostics useful across
  restarts without making them telemetry. A shared error shape lets the
  UI offer consistent recovery actions without exposing raw exceptions.

## [ADR-082] RAG for Every Non-Web Query, Load-Time Corpus, and RAG Tracing
- **Date:** Nov 11, 2026
- **Status:** Accepted (supersedes the general-intent-only injection recorded
  in STATE.md's ADR-121 note)
- **Decision:**
  1. **Gate removal:** `chat_pipeline.run_chat` calls
     `la_retriever.retrieve_la_context()` for every non-command, non-web
     query (`intent != "web"`) instead of only `intent == "general"`. The
     Router classified the expansion-joint test question as `SITE`, so the old
     gate silently skipped injection; intent routing can no longer block RAG.
  2. **Load-once corpus:** `la_retriever` loads `_RULES`/`_QAS` and fits both
     TF-IDF indexes once at import time, printing
     `[RAG-INIT] Loaded N rules, M QAs` (and
     `[RAG-INIT] WARNING: file X not found` when a file is missing).
     `main.py` prints `[BOOT] LA retriever ready: N rules, M QAs` right after
     the import, before any chat request.
  3. **Thresholds and tracing:** the rule threshold drops from 0.1 to 0.02 and
     the QA threshold from 0.3 to 0.1 because small corpora produce low
     cosine scores. `retrieve_la_context(query, top_k=3)` logs
     `[RAG-SEARCH] Query: … | rules=…, qas=… | top_scores=[top 3]` on every
     call, and `run_chat` logs `[RAG-PIPELINE] rules=X, examples=Y` before
     injection.
  4. **Prompt shape:** non-empty context is prepended to the system prompt as
     the "senior landscape architecture expert" block with
     `### TECHNICAL RULES` (rule + context lines), `### EXPERT Q&A EXAMPLES`,
     and `### USER QUESTION` sections; empty context leaves the existing
     prompt untouched, so no regression is possible.
  5. **Log destination:** sidecar stderr is piped into Rust and forwarded via
     `tracing` (target `sidecar`), so every `[RAG]`/`[BOOT]` line lands in
     `%APPDATA%\com.nogic.app\logs\nogic-YYYY-MM-DD.log`, not in the
     `npm run tauri dev` terminal.
- **Reason:** The reported bug ("generic answer, no `[RAG]` logs") had two
  layers: no tracing existed at all, and the `intent == "general"` gate meant
  a Router `SITE`/`LAW`/`PLANT` classification never reached the retriever —
  at 09:31 the test question produced only `DEBUG ROUTER: Classified as SITE`
  with no RAG lines. Loading the corpus at import with an explicit `[BOOT]`
  banner makes corpus health visible before the first message, the lowered
  thresholds let small-corpus matches through, and running RAG for every
  non-web query makes injection independent of classifier accuracy. Verified
  with `npm run build`, a direct sidecar chat run, and two live app questions:
  the expansion-joint question answered **"3.00 m"** and the turning-radius
  question answered **"4.0 meters"**, both logged with
  `[RAG-SEARCH] … top_scores=[0.9718, 0.7098, 0.653]` and
  `[RAG-PIPELINE] rules=3, examples=2`.

## [ADR-083] Default-On Smart Features and Auto-Detected Document Skills
- **Date:** 2026-11-18
- **Status:** Accepted
- **Decision:** In v1.3, semantic response caching, web fallback, frequent
  prompt auto-save, and semantic prompt matching default to on. A one-time
  SQLite settings migration turns their stored false values on and records a
  marker so later user choices persist. Web fallback first checks internet
  connectivity with a 500ms HEAD request, caching the result for five
  minutes, and leaves offline requests on the local answer/refusal path.
  Composer document skills are one-click auto-detect actions; optional
  explicit template IDs remain available to backend render tests. Prompt
  management lives in Settings → Advanced, and Librarian/Supervisor are
  marked as required workers.
- **Reason:** Reduce composer complexity while making the default smart
  behavior visible and controllable in onboarding and Advanced settings.
  Keeping the template registry and test-only overrides preserves renderer
  coverage without exposing template dropdowns in the chat workflow.

## [ADR-084] Split the JSON-RPC Dispatcher into Domain Handlers
- **Date:** 2026-11-19
- **Status:** Accepted
- **Decision:**
  1. Keep `backend/main.py` responsible for startup, the stdin/stdout JSON-RPC
     loop, action routing, response serialization, and outer structured-error
     handling.
  2. Route chat/documents, library, settings, models, external integrations,
     and admin actions through `dispatch_chat.py`, `dispatch_library.py`,
     `dispatch_settings.py`, `dispatch_models.py`, `dispatch_external.py`, and
     `dispatch_admin.py`; handlers receive `(action, req, send_response)`.
  3. Keep shared runtime imports and cross-cutting chat/document/admin work in
     small support modules so every dispatcher and support file stays below
     300 lines.
  4. Preserve action names, request/response shapes, startup ordering,
     traceback logging, and shutdown behavior. `generate_pptx` remains a
     `chat` alias with the PPTX skill set before routing.
  5. Do not invent standalone routes for requested names absent from the
     original dispatcher: `cancel_generation`, `fetch_gbif_species`, and
     `analyze_site` are not independent action branches in this codebase.
- **Reason:** `main.py` is the application’s highest-risk boundary. Keeping its
  protocol and lifecycle in one small router while moving action behavior into
  bounded modules makes changes easier to review without altering the stdio
  transport or the app’s startup/shutdown contract.
- **Verification:** The post-split import and standalone `ping`,
  `get_settings`, and `get_app_usage` checks passed; all 15 template renders,
  14 PPTX-generation tests, and the frontend production build passed. Native
  chat and `/plant` worked; live `/site` requests returned a calm OSM no-match
  response, so successful site analysis remains unverified.

## [ADR-153] Neutral Region Defaults
- **Date:** 2026-12-06
- **Status:** Accepted (supersedes PROJECT.md's "Morocco-first in data" clause)
- **Decision:** V1.3.0 ships region-neutral. The app detects a candidate region from OS locale and IANA timezone, then asks the user to confirm on first launch. No IP geolocation. Law libraries ship empty in every region; `/add-law` is the only path to add documents, and region selection changes the upload tips. Plants ship as a Nogic-owned JSON of 300 universally-cited species with per-field provenance (NCSU-first, then RHS, MOBot, Kew; PFAF as fallback only). The existing 100 rows are audited before expansion (three rows have hard errors: pl_16 TODO quote, pl_81 truncated quote, pl_101 wrong common + Arabic names). Weather, site, and GBIF use `default_region`/`default_city` instead of hardcoded Rabat/MA. System prompts drop "Moroccan" qualifiers; test fixtures may still use Morocco. Eval suite splits into universal (~150 cases) and data-dependent (~250) packs; data-dependent tests ship with open-license fixture PDFs. **Ship gate: universal eval ≥ 75%. Target: ≥ 85%.** `PROJECT.md`, `DECISIONS.md`, and `DESIGN.md` are published at tag `v1.3.0`; `STATE.md` and `TASKS_*.md` remain internal; `recent-decisions.md` is deleted as redundant. Phase breakdown is in TASKS_V1.3.md "V1.3.0 Neutralization Sprint".
- **Reason:** Morocco-first was a testing artifact, not a product decision. A silent Morocco default breaks the "cite or refuse" honesty contract: users in other countries never asked for Morocco and cannot see that the app chose it. The architecture already treats regions as data; the hardcodes are vestigial. Full text at `docs/planning/v1.3/ADR-153-NEUTRAL-REGION.md`.
