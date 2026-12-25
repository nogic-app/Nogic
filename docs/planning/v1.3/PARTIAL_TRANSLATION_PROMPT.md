# Partial Translation Prompt

Translate ONLY the keys in the JSON below from English to {LANGUAGE}.
Keep the exact same JSON structure. Do not add, remove, or rename keys.
Do not translate brand names: "Nogic", "Supervisor", "Architect", "Scout", "Scribe", "Router", "Librarian", "Judge", "GBIF", "Tesseract", "Ollama", "Tauri".
Preserve all placeholders like {name}, {count}.

English source:
```json
{
  "modelBehavior": {
    "temperatureDesc": "Lower is more factual, higher is more creative.",
    "contextWindowDesc": "Larger context remembers more of the chat, but uses more VRAM.",
    "keepInMemoryDesc": "Keeping the model loaded uses VRAM but makes responses instant. Unloading frees VRAM for other apps.",
    "unloadImmediately": "Unload immediately"
  },
  "settings": {
    "aiPersonaPlaceholder": "e.g., You are a strict academic tutor. Always answer in French.",
    "aiPersonaDesc": "Customize how the AI speaks to you. Leave blank for the default Nogic landscape architect persona.",
    "resetToDefault": "Reset to default",
    "autoSaveFrequentPrompts": "Auto-save frequent prompts to Library",
    "aiSettingsTitle": "AI Settings"
  },
  "sidebar": {
    "stopGenerating": "Stop generating",
    "collapse": "Collapse sidebar",
    "expand": "Expand sidebar",
    "newChat": "New chat",
    "settings": "Settings",
    "searchPlaceholder": "Search"
  },
  "chat": {
    "cancel": "Cancel",
    "save": "Save",
    "editMessage": "Edit message",
    "regenerateResponse": "Regenerate response",
    "previousBranch": "Previous branch",
    "nextBranch": "Next branch"
  },
  "pdf": {
    "previousPage": "Previous page",
    "nextPage": "Next page",
    "zoomIn": "Zoom in",
    "zoomOut": "Zoom out"
  },
  "plantUpload": {
    "genusSpeciesPlaceholder": "Genus species",
    "commonNamePlaceholder": "e.g. romarin",
    "sourceNamePlaceholder": "e.g. Kew POWO",
    "sourceUrlPlaceholder": "https://",
    "sourceQuotePlaceholder": "Paste the exact sentence that supports this entry."
  },
  "lawUpload": {
    "countryCodePlaceholder": "e.g. SA",
    "unitedStates": "United States",
    "europeanUnion": "European Union",
    "unitedKingdom": "United Kingdom"
  },
  "project": {
    "createProject": "Create project",
    "projectName": "Project Name",
    "unassignedChats": "Unassigned chats",
    "noUnassignedChats": "No unassigned chats."
  },
  "errors": {
    "panelCrashed": "Something went wrong in this panel."
  },
  "generatedFile": {
    "fileMovedOrDeleted": "File moved or deleted",
    "couldNotCreateFile": "Could not create the file",
    "generatedJustNow": "Generated just now"
  },
  "promptLibrary": {
    "title": "Prompt library",
    "loading": "Loading prompts…",
    "noSavedPrompts": "No saved prompts yet."
  },
  "webSources": {
    "title": "Web sources"
  },
  "titleBar": {
    "minimize": "Minimize",
    "close": "Close"
  },
  "workspace": {
    "clearMemory": "Clear memory (keep visible history)"
  },
  "changelog": {
    "messageBranching": "Message Editing, Regeneration & Branching (< 1 / 2 >)",
    "promptLibraryFeature": "Prompt Library with auto-save and semantic matching",
    "nativePdfViewer": "Native PDF Viewer with 'Open at page N'",
    "webFallback": "Web Fallback with an 'Unverified' badge",
    "databaseBackup": "Database Backup & Automatic Backups",
    "gotIt": "Got it"
  },
  "factoryReset": {
    "resetPlaceholder": "RESET"
  },
  "tesseract": {
    "title": "Tesseract OCR"
  },
  "supervisor": {
    "title": "The Supervisor"
  }
}
```

Output ONLY the translated JSON. No markdown fences, no explanations.
