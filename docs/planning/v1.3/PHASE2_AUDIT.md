# V1.3 Phase 2 Audit

**Date:** 2026-11-18  
**Scope:** Read-only audit of `backend/` and `Nogic/src/`. This report is the
only requested deliverable created; application code, locales, and settings
were not modified. Findings reflect the current worktree, which already
contains many unrelated local changes.

## Summary

Counts are findings; repeated string occurrences are grouped under their
shared issue. File-size violations are counted per file.

| Category | P0 count | P1 count | P2 count |
|---|---:|---:|---:|
| File-size compliance | 6 | 13 | 0 |
| Hardcoded English UI copy | 0 | 1 | 0 |
| Stale code and unused symbols | 0 | 13 | 3 |
| Locale key coverage | 0 | 0 | 0 |
| Onboarding copy and localization | 0 | 1 | 0 |
| SQLite configuration | 0 | 1 | 0 |
| Dependencies | 0 | 1 | 0 |
| Potential dead frontend files | 0 | 0 | 1 |
| Build output | 0 | 0 | 1 |
| **Total** | **6** | **30** | **5** |

P0/P1 file-size priorities follow the requested thresholds (`>500` / `300–500`
lines). Other priorities indicate ship-blocker (P0), should-fix (P1), or
nice-to-have (P2) severity.

## Audit 1 — File-size compliance

Files over 300 lines:

| File | Lines | Category | Priority |
|---|---:|---|---|
| `Nogic/src/Workspace.tsx` | 1,141 | frontend | P0 |
| `Nogic/src/WorkspaceContent.tsx` | 350 | frontend | P1 |
| `Nogic/src/components/LawUploadCard.tsx` | 375 | frontend | P1 |
| `Nogic/src/components/SettingsGeneral.tsx` | 301 | frontend | P1 |
| `Nogic/src/components/SettingsModels.tsx` | 305 | frontend | P1 |
| `Nogic/src/components/Sidebar.tsx` | 777 | frontend | P0 |
| `Nogic/src/components/SidebarSections.tsx` | 467 | frontend | P1 |
| `Nogic/src/usePythonMessages.ts` | 302 | frontend | P1 |
| `backend/ai_skills.py` | 387 | backend | P1 |
| `backend/chat_engine.py` | 441 | backend | P1 |
| `backend/chat_pipeline.py` | 833 | backend | P0 |
| `backend/db.py` | 1,085 | backend | P0 |
| `backend/law_ingest.py` | 312 | backend | P1 |
| `backend/main.py` | 1,916 | backend | P0 |
| `backend/model_actions.py` | 309 | backend | P1 |
| `backend/pptx_skill.py` | 1,033 | backend | P0 |
| `backend/scrape_plants.py` | 308 | backend | P1 |
| `backend/test_pptx_generation.py` | 342 | backend | P1 |
| `backend/test_pptx_visual_slots.py` | 305 | backend | P1 |

## Audit 2 — Hardcoded English UI strings

The following user-facing copy is present as JSX text, a literal accessibility
attribute, or an unlocalized template literal. Suggested keys are
recommendations, not existing keys. Empty/decorative `alt` text and the
product-name-only `alt="Nogic"` occurrences are omitted. No literal static
English `placeholder` value was found in the scan.

### JSX text nodes

| File:Line | String | Suggested i18n key |
|---|---|---|
| `Nogic/src/components/AutomaticBackupSetting.tsx:113` | Auto-backups are saved in your Nogic data folder. | `backup.savedLocation` |
| `Nogic/src/components/ClearLawLibraryModal.tsx:60` | This will delete all indexed law articles and PDF files. This cannot be undone. | `lawLibrary.clearWarning` |
| `Nogic/src/components/Composer.tsx:265` | Runs on your machine. Nothing leaves it unless you turn on Web. | `composer.localWebAssurance` |
| `Nogic/src/components/LawUploadCard.tsx:224` | Cancelled. Nothing was added. | `lawUpload.cancelled` |
| `Nogic/src/components/LawUploadCard.tsx:238` | Nogic will read the PDF and cite it by the name you give it. | `lawUpload.description` |
| `Nogic/src/components/LawUploadCard.tsx:369` | Running OCR and extracting text. This may take a minute for scanned documents... | `lawUpload.ocrProgress` |
| `Nogic/src/components/PdfViewerPanel.tsx:214` | Could not load this law PDF. | `pdfViewer.loadError` |
| `Nogic/src/components/PlantUploadCard.tsx:179` | Cancelled. Nothing was added to the table. | `plantUpload.cancelled` |
| `Nogic/src/components/PlantUploadForm.tsx:88` | Nogic will only suggest plants that are in this table, and cite the source you give. | `plantUpload.tableDescription` |
| `Nogic/src/components/SettingsAdvanced.tsx:188` | Back up or restore your local chats, laws, and plant library. | `settingsAdvanced.backupDescription` |
| `Nogic/src/components/SettingsMemory.tsx:153` | No files saved yet. Attach a file in a chat to see it here. | `settingsMemory.emptyFiles` |
| `Nogic/src/components/SidebarSections.tsx:138` | No matches found. | `sidebar.noMatches` |
| `Nogic/src/components/StartupError.tsx:60` | The Nogic engine failed to start. | `startupError.title` |
| `Nogic/src/components/StartupError.tsx:63` | Please check your antivirus or restart the app. | `startupError.recoveryHint` |
| `Nogic/src/components/WorkspaceView.tsx:203` | Tip: Nogic automatically saves prompts you use frequently to your Prompt Library. You can manage this in Settings → Advanced. | `workspace.promptAutoSaveTip` |

### Short JSX labels, statuses, and actions

These are also literal JSX text (not `t(...)` calls); they are included even
when they are not sentence-shaped.

| File:Line | String | Suggested i18n key |
|---|---|---|
| `Nogic/src/components/AutomaticBackupSetting.tsx:98` | Automatic Backups | `backup.title` |
| `Nogic/src/components/AutomaticBackupSetting.tsx:107-110` | Off; Daily; Weekly; Monthly | `backup.frequencyOff`; `backup.frequencyDaily`; `backup.frequencyWeekly`; `backup.frequencyMonthly` |
| `Nogic/src/components/ChangelogModal.tsx:36` | What's New in v1.2.0 | `changelog.title` |
| `Nogic/src/components/ChangelogModal.tsx:44`, `:46-47` | Per-Chat Drafts keep unsent text when switching chats; Full-Text Global Search; Law & Plant Library Manager | `changelog.drafts`; `changelog.globalSearch`; `changelog.libraryManager` |
| `Nogic/src/components/ClearLawLibraryModal.tsx:47`, `:74` | Clear Law Library | `lawLibrary.clearTitle`; `lawLibrary.clearAction` |
| `Nogic/src/components/ClearLawLibraryModal.tsx:66`, `Nogic/src/components/CreateProjectModal.tsx:87`, `Nogic/src/components/DeleteMemoryModal.tsx:119`, `Nogic/src/components/FactoryResetModal.tsx:99`, `Nogic/src/components/LawUploadCard.tsx:356`, `Nogic/src/components/PlantUploadForm.tsx:227` | Cancel | `common.cancel` |
| `Nogic/src/components/Composer.tsx:234`, `:236` | Fast; Think | `composer.fastMode`; `composer.thinkMode` |
| `Nogic/src/components/ComposerMenu.tsx:116`, `:120` | Add File; Skills | `composer.addFile`; `composer.skills` |
| `Nogic/src/components/ComposerModeToggles.tsx:45`, `:55` | DeepThink; Web | `composer.deepThink`; `composer.web` |
| `Nogic/src/components/CreateProjectModal.tsx:88` | Save | `common.save` |
| `Nogic/src/components/DeleteMemoryModal.tsx:83`, `:96` | Delete memory; Choose what to delete from Nogic’s memory: | `memory.deleteTitle`; `memory.deletePrompt` |
| `Nogic/src/components/ErrorBoundary.tsx:52` | Reload | `common.reload` |
| `Nogic/src/components/FactoryResetModal.tsx:63`, `:76`, `:80-82`, `:94` | Factory reset; warning text; To confirm, type RESET below; Models installed in Ollama are not removed. | `factoryReset.title`; `factoryReset.warning`; `factoryReset.confirmInstruction`; `factoryReset.modelNote` |
| `Nogic/src/components/GeneratedFileCard.tsx:107`, `:128`, `:159`, `:170`, `:178` | Create again; Try again; Template:; Open; Save as... | `generatedFile.createAgain`; `generatedFile.tryAgain`; `generatedFile.template`; `generatedFile.open`; `generatedFile.saveAs` |
| `Nogic/src/Workspace.tsx:1107`, `:1127` | Loading... | `common.loading` |
| `Nogic/src/components/LawUploadCard.tsx:209`, `:213`, `:235`, `:246`, `:262`, `:272`, `:297`, `:300`, `:320`, `:330` | Saved. {name} is now in your library, and I will cite it by that name.; Library ·; Add a law; Country; International / Other; 2-letter country code; Drop the PDF here, or choose a file; PDF only; Remove; Name | `lawUpload.saved`; `lawUpload.libraryLabel`; `lawUpload.addTitle`; `lawUpload.country`; `lawUpload.countryOther`; `lawUpload.countryCodePlaceholder`; `lawUpload.dropPrompt`; `lawUpload.pdfOnly`; `common.remove`; `lawUpload.name` |
| `Nogic/src/components/LawUploadCard.tsx:257-258` | Morocco; France | `countries.morocco`; `countries.france` |
| `Nogic/src/components/Message.tsx:116`, `:228` | Reasoning; Cached | `message.reasoning`; `message.cached` |
| `Nogic/src/components/ModelBehaviorSettings.tsx:107` | Forever | `modelBehavior.keepAliveForever` |
| `Nogic/src/components/ModelBehaviorSettings.tsx:104` | 5m (Default) | `modelBehavior.keepAliveDefault5m` |
| `Nogic/src/components/PdfViewerPanel.tsx:209`, `:241` | Loading PDF…; Cited passage of {total} | `pdfViewer.loading`; `pdfViewer.citedPassageOf` |
| `Nogic/src/components/PlantUploadCard.tsx:161-162` | Saved. {name} is now in the verified table. | `plantUpload.saved` |
| `Nogic/src/components/PlantUploadCard.tsx:169` | Table · plants | `plantUpload.tableLabel` |
| `Nogic/src/components/PlantUploadForm.tsx:85`, `:95`, `:110`, `:170`, `:184`, `:200` | Add a plant; Latin name; Common name; Source; Source URL; Verbatim quote from the source | `plantUpload.addTitle`; `plants.latinName`; `plants.commonName`; `plants.source`; `plants.sourceUrl`; `plants.sourceQuote` |
| `Nogic/src/components/SettingsAbout.tsx:144`, `:147` | Version; What's new? | `settingsAbout.version`; `settingsAbout.whatsNew` |
| `Nogic/src/components/SettingsAdvanced.tsx:185`, `:205` | Database Management; Restore Database | `settingsAdvanced.databaseManagement`; `settingsAdvanced.restoreDatabase` |
| `Nogic/src/components/SettingsModelOverview.tsx:130` | Unload Model | `models.unloadModel` |
| `Nogic/src/components/SidebarSections.tsx:134`, `:244`, `:269`, `:281`, `:293`, `:308`, `:414`, `:440` | Searching messages...; Share; Export as PDF; Export as Word; Export as Markdown; Delete; Add Chat to Project; Delete Project | `sidebar.searchingMessages`; `common.share`; `export.asPdf`; `export.asWord`; `export.asMarkdown`; `common.delete`; `projects.addChat`; `projects.delete` |
| `Nogic/src/components/StreamingTicker.tsx:41` | Extractive mode (small model) | `streaming.extractiveMode` |
| `Nogic/src/components/UnverifiedWebBadge.tsx:10` | Unverified Web Result | `web.unverifiedResult` |
| `Nogic/src/components/WorkspaceView.tsx:177`, `:213`, `:233-234` | on this machine; Dismiss; Tokens: in / out | `workspace.onThisMachine`; `common.dismiss`; `usage.tokens`; `usage.in`; `usage.out` |
| `Nogic/src/components/ChatFileCard.tsx:122` | Nogic {type} document.{extension} | `generatedFile.defaultName` |

### Literal accessibility attributes

| File:Line | String | Suggested i18n key |
|---|---|---|
| `Nogic/src/components/AttachedSkillPill.tsx:43` | Remove document skill | `common.removeDocumentSkill` |
| `Nogic/src/components/ChangelogModal.tsx:38` | Close | `common.close` |
| `Nogic/src/components/ClearLawLibraryModal.tsx:51` | Close clear law library | `common.closeClearLawLibrary` |
| `Nogic/src/components/Composer.tsx:224` | Reasoning mode | `composer.reasoningMode` |
| `Nogic/src/components/ComposerMenu.tsx:103` | Skills | `composer.skills` |
| `Nogic/src/components/ComposerModeToggles.tsx:33` | DeepThink | `composer.deepThink` |
| `Nogic/src/components/ComposerModeToggles.tsx:49` | Web search | `composer.webSearch` |
| `Nogic/src/components/DeleteMemoryModal.tsx:87` | Close delete memory | `common.closeDeleteMemory` |
| `Nogic/src/components/FactoryResetModal.tsx:67` | Close factory reset | `common.closeFactoryReset` |
| `Nogic/src/components/PdfViewerPanel.tsx:181` | Close PDF viewer | `pdfViewer.close` |
| `Nogic/src/components/PlantUploadCard.tsx:165` | Saved plant | `plantUpload.savedPlant` |
| `Nogic/src/components/PlantUploadForm.tsx:125` | Water | `plants.water` |
| `Nogic/src/components/PlantUploadForm.tsx:147` | Sun | `plants.sun` |
| `Nogic/src/components/SettingsGeneral.tsx:115` | Appearance | `settingsGeneral.appearance` |
| `Nogic/src/components/SettingsModal.tsx:86` | Settings sections | `settings.sections` |
| `Nogic/src/components/SettingsModelList.tsx:192` | Delete {model} | `models.deleteModel` |
| `Nogic/src/components/SettingsModelList.tsx:193` | Delete {model} | `models.deleteModel` |
| `Nogic/src/components/SettingsModelList.tsx:219` | Pulling {model} | `models.pullingModel` |
| `Nogic/src/components/SidebarSections.tsx:183`, `:365` | Pinned | `sidebar.pinned` |
| `Nogic/src/components/SidebarSections.tsx:191`, `:371` | More actions for {name} | `sidebar.moreActionsFor` |
| `Nogic/src/components/Sidebar.tsx:732` | Synthesizing knowledge... | `sidebar.synthesizingKnowledge` |
| `Nogic/src/components/Sidebar.tsx:735` | Synthesizing knowledge | `sidebar.synthesizingKnowledge` |
| `Nogic/src/components/SlashCommandList.tsx:57` | Slash commands | `composer.slashCommands` |
| `Nogic/src/components/SourceFooter.tsx:58` | Law source {source} | `sources.lawSource` |
| `Nogic/src/components/SourceFooter.tsx:67` | Show law sources | `sources.showLawSources` |
| `Nogic/src/components/StartupError.tsx:43` | Startup error | `startupError.label` |
| `Nogic/src/components/StreamingTicker.tsx:28` | [{worker}] {action} | `streaming.workerAction` |
| `Nogic/src/components/WebSources.tsx:66` | Show web sources | `sources.showWebSources` |
| `Nogic/src/components/WelcomeScreen.tsx:21` | Welcome | `welcome.label` |
| `Nogic/src/components/WorkspaceView.tsx:159` | Clear memory | `workspace.clearMemory` |
| `Nogic/src/components/WorkspaceView.tsx:209` | Dismiss auto-save tip | `workspace.dismissAutoSaveTip` |

### User-facing template literals

Dynamic error text and confirmations also need translation; class-name
template literals and developer-only logging strings are excluded.

| File:Line | String | Suggested i18n key |
|---|---|---|
| `Nogic/src/Workspace.tsx:501` | Here are the commands you can use: [command-help content] | `workspace.commandHelp` |
| `Nogic/src/Workspace.tsx:602` | Unable to look up that plant: {error} | `errors.plantLookup` |
| `Nogic/src/Workspace.tsx:703`, `:725`, `:804`, `:915` | Unable to send message: {error} | `errors.sendMessage` |
| `Nogic/src/components/ClearLawLibraryModal.tsx:33` | Nogic could not clear the law library: {error} | `errors.clearLawLibrary` |
| `Nogic/src/components/Composer.tsx:139` | Nogic could not save that file: {error} | `errors.saveFile` |
| `Nogic/src/components/DeleteMemoryModal.tsx:67` | Nogic could not delete that memory: {error} | `errors.deleteMemory` |
| `Nogic/src/components/DocumentModal.tsx:38` | Could not load bundled document {name}. | `errors.loadDocument` |
| `Nogic/src/components/FactoryResetModal.tsx:48` | Nogic could not reset the app: {error} | `errors.factoryReset` |
| `Nogic/src/components/FilePill.tsx:51` | Too Large · {size} · {limit} | `files.tooLarge` |
| `Nogic/src/components/ModelCard.tsx:44` | Could not download {model}. | `errors.downloadModel` |
| `Nogic/src/components/SettingsAbout.tsx:89` | Could not open {target}. | `errors.openTarget` |
| `Nogic/src/components/SettingsAdvanced.tsx:173` | Nogic could not open the data folder: {error} | `errors.openDataFolder` |
| `Nogic/src/components/SettingsMemory.tsx:124` | Nogic could not open the memory folder: {error} | `errors.openMemoryFolder` |
| `Nogic/src/components/SettingsModels.tsx:109`, `:110`, `:116` | Could not download Whisper {model}; Ollama could not pull {model}; Failed to download model {model}. | `errors.downloadWorkerModel` |
| `Nogic/src/components/SettingsModels.tsx:166`, `:172`, `:187`, `:193` | Ollama could not unload {model}; Failed to unload {model}; Could not remove {model}; Failed to remove {model}. | `errors.manageModel` |
| `Nogic/src/components/SidebarSections.tsx:432` | Delete project "{name}" and all its chats? | `projects.deleteConfirmation` |
| `Nogic/src/components/sidebarChatExport.ts:23`, `:54`, `:56-57`, `:108`, `:167`, `:174` | Could not export/open the {format} export; export was written to {path} but Nogic could not open it automatically; sidecar export failure; timeout; request failure. | `errors.exportChat` |
| `Nogic/src/components/PdfViewerPanel.tsx:97` | PDF viewer: {name} | `pdfViewer.label` |
| `Nogic/src/components/SourceFooter.tsx:58` | Law source {name} | `sources.lawSource` |
| `Nogic/src/sidecarRequest.ts:59`, `:71`, `:84` | The sidecar returned an invalid {action} response.; The sidecar could not complete {action}.; The sidecar did not answer {action}. | `errors.invalidSidecarResponse`; `errors.sidecarAction`; `errors.sidecarTimeout` |
| `Nogic/src/usePythonMessages.ts:208`, `:213` | Unknown sidecar error.; Could not read the plant table: {detail} | `errors.unknownSidecar`; `errors.readPlantTable` |

`workspace.commandHelp` is a multiline Markdown string, not a short label. It
contains explanatory copy for `/add-law`, `/add-plant`, `/plant`, and `/site`,
plus the GBIF/weather notes and DeepThink/Web/Fast/Think instructions at
`Nogic/src/Workspace.tsx:501-521`; translate that complete block rather than
only its opening sentence.

## Audit 3 — Stale code

### Markers and debug output

| Priority | Finding |
|---|---|
| P1 | `backend/chat_engine.py:201` prints `DEBUG REASONING CHUNK`. |
| P1 | `backend/model_actions.py:179` prints `DEBUG PULL ERROR`. |
| P1 | `backend/model_actions.py:214` prints `DEBUG PULL: Attempting to pull model`. |
| P1 | `Nogic/src/components/PlantCard.tsx:23` contains a TODO comment about the quote placeholder. `backend/data/plants.json:171` has `source_quote: "[TODO: quote from Kew]"`; verify/supply this provenance quote. |
| P2 | `Nogic/src/hooks/useModelRequests.ts:95` and `Nogic/src/components/Sidebar.tsx:161` use `console.log` for model-download and learning events. |
| P2 | `Nogic/src/components/sidebarChatExport.ts:76` warns to the console when an export is already in progress; this is not an error handler. `SettingsAbout.tsx:101`'s `console.warn` is inside a failure handler and is not included. |

No other `TODO`, `FIXME`, `HACK`, `XXX`, or matching Python `DEBUG` print
markers were found in the scanned code.

### Unused imports and TypeScript locals

`ruff check --select F401 backend` reports:

| File:Line | Unused symbol |
|---|---|
| `backend/auto_backup.py:7` | `pathlib.Path` |
| `backend/whisper_actions.py:6` | `time` |

`npx tsc --noUnusedLocals --noEmit` reports:

| File:Line | Unused symbol |
|---|---|
| `Nogic/src/chatStreamUpdates.ts:36` | `isGeneratedFileType` |
| `Nogic/src/components/SettingsMemory.tsx:128` | `removeFact` |
| `Nogic/src/usePythonMessages.ts:1` | `invoke` |
| `Nogic/src/usePythonMessages.ts:18` | `isTokenUsage` |
| `Nogic/src/WorkspaceContent.tsx:4` | `lawSourceLabel` |
| `Nogic/src/WorkspaceContent.tsx:7` | `toPlantCard` |

### Potential dead frontend files

These six candidates had no matching reference from another TypeScript/TSX
source file. Confirm entry-point/build/runtime usage before deleting:

- `Nogic/src/components/ClearLawLibraryModal.tsx`
- `Nogic/src/components/ExternalApisSetting.tsx`
- `Nogic/src/components/ModelAdvisorHero.tsx`
- `Nogic/src/components/SettingsModelList.tsx`
- `Nogic/src/components/SettingsModelOverview.tsx`
- `Nogic/src/vite-env.d.ts` (likely a Vite type declaration, not a removable module)

## Audit 4 — Locale completeness

`python scripts/merge_translations.py --validate-all` passes:

- Total English key count: **479**
- Locale files: **18/18**
- Missing keys: **0**
- Keys present only in `en.json`: **0**
- All locales have the same key set, including `generatedFile.pptxUnavailableToast`.

Key parity does not guarantee translated values. The `onboarding.step5Body`
value is still the same English copy in all 18 locale files; see Audit 7.

## Audit 5 — Configuration drift

Values were read read-only from `backend/nogic.db`, the development database
selected by `backend/db.py`. Eight requested values match; the batch size does
not meet the requested minimum.

| Setting | SQLite value | Expected | Result |
|---|---|---|---|
| `enable_semantic_cache` | `"true"` | `"true"` | Pass |
| `web_fallback_enabled` | `"true"` | `"true"` | Pass |
| `auto_save_prompts` | `"true"` | `"true"` | Pass |
| `semantic_auto_save` | `"true"` | `"true"` | Pass |
| `enable_subconscious` | `"true"` | `"true"` | Pass |
| `subconscious_batch_size` | `"1"` | `>= 5` | **P1 — below minimum** |
| `worker_judge_model` | `"qwen3.5:2b"` | `"qwen3.5:2b"` | Pass |
| `worker_librarian_model` | `"nomic-embed-text"` | `"nomic-embed-text"` | Pass |
| `worker_architect_model` | `"qwen2.5-coder:1.5b"` | `"qwen2.5-coder:1.5b"` | Pass |

## Audit 6 — Dependency audit

- Backend venv `pip check`: **No broken requirements found.**
- `requirements.txt`: **21/21** required distributions are installed and all
  corresponding top-level imports succeeded.
- Version drift: `matplotlib==3.9.2` is pinned in `backend/requirements.txt`,
  while the venv has **3.11.2**. This did not produce a `pip check` conflict
  because the installed package remains usable, but the environment does not
  match the manifest (P1).

## Audit 7 — Onboarding copy

`Nogic/src/locales/en.json:383` currently says:

> Nogic can silently enhance your experience: caching repeated questions, searching the web when local data is missing (requires internet), and saving your frequent prompts. Everything runs locally; nothing leaves your machine unless you enable web search.

This incorrectly says the user must enable web search even though the default
is on. `OnboardingWizard.tsx:258-262` renders `onboarding.step5Body` and
`onboarding.step5Hint`. The same stale English `step5Body` exists in **all 18**
locale JSON files; mark all 18 for retranslation after replacing the source.

Requested replacement:

> Web fallback is enabled by default. When local data is missing, Nogic can search the web for unverified answers.

`ChangelogModal.tsx:49` instead renders `changelog.webFallback`, the short
feature bullet “Web Fallback with an 'Unverified' badge”; it does not display
the onboarding explanation. Therefore the corrected explanatory copy is not
currently shown in the changelog modal. No locale or component changes were
made because this request explicitly required an audit-only code scope.

## Build verification

`npm run build` in `Nogic/`: **passed** (`tsc` and Vite production build).
Vite emitted a non-blocking warning: the main JavaScript chunk is about
1,517 kB (430 kB gzip), above its 500 kB advisory threshold (P2).

