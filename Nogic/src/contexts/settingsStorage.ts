import { isRecord } from "../sidecarRequest.ts";
import {
  CONTEXT_WINDOWS,
  LANG_MAP,
  MODEL_KEEP_ALIVE_VALUES,
  SUBCONSCIOUS_BATCH_SIZES,
  THEMES,
  UI_FONT_OPTIONS,
  type Settings,
  type SubconsciousBatchSize,
  type Theme,
} from "./settingsSchema.ts";

function booleanValue(value: unknown): boolean | undefined {
  if (value === "true") return true;
  if (value === "false") return false;
  return undefined;
}

/** Validate the flat key/value rows returned by the settings table. */
export function storedSettings(value: unknown): Partial<Settings> {
  if (!isRecord(value)) return {};
  const next: Partial<Settings> = {};
  if (THEMES.includes(value.theme as Theme)) {
    next.theme = value.theme as Theme;
  }
  if (typeof value.language === "string" && value.language in LANG_MAP) {
    next.language = value.language;
  }
  if (
    typeof value.ui_font === "string" &&
    UI_FONT_OPTIONS.includes(value.ui_font as (typeof UI_FONT_OPTIONS)[number])
  ) {
    next.ui_font = value.ui_font;
  }
  if (typeof value.userName === "string") {
    next.userName = value.userName;
  }
  if (typeof value.default_location === "string") {
    next.default_location = value.default_location;
  }
  if (typeof value.worker_router_model === "string") {
    next.worker_router_model = value.worker_router_model;
  }
  if (typeof value.worker_librarian_model === "string") {
    next.worker_librarian_model = value.worker_librarian_model;
  }
  if (typeof value.worker_architect_model === "string") {
    next.worker_architect_model = value.worker_architect_model;
  }
  if (typeof value.worker_judge_model === "string") {
    next.worker_judge_model = value.worker_judge_model;
  }
  if (typeof value.worker_scout_model === "string") {
    next.worker_scout_model = value.worker_scout_model;
  }
  if (typeof value.worker_scribe_model === "string") {
    next.worker_scribe_model = value.worker_scribe_model;
  }
  if (typeof value.activeModel === "string") {
    next.activeModel = value.activeModel.trim() || null;
  }
  if (typeof value.temperature === "string") {
    const temperature = Number(value.temperature);
    if (Number.isFinite(temperature) && temperature >= 0 && temperature <= 1) {
      next.temperature = Math.round(temperature * 10) / 10;
    }
  }
  if (typeof value.contextWindow === "string") {
    const contextWindow = Number(value.contextWindow);
    if (CONTEXT_WINDOWS.includes(contextWindow as (typeof CONTEXT_WINDOWS)[number])) {
      next.contextWindow = contextWindow;
    }
    if (
      typeof value.modelKeepAlive === "string" &&
      MODEL_KEEP_ALIVE_VALUES.includes(
        value.modelKeepAlive as (typeof MODEL_KEEP_ALIVE_VALUES)[number],
      )
    ) {
      next.modelKeepAlive = value.modelKeepAlive;
    }
  }
  if (typeof value.persona === "string") {
    next.persona = value.persona;
  }
  if (typeof value.seen_version === "string") {
    next.seen_version = value.seen_version.trim() || undefined;
  }
  const showSources = booleanValue(value.showSources);
  if (showSources !== undefined) next.showSources = showSources;
  const sendWithEnter = booleanValue(value.sendWithEnter);
  if (sendWithEnter !== undefined) next.sendWithEnter = sendWithEnter;
  const enableShortcuts = booleanValue(value.enableShortcuts);
  if (enableShortcuts !== undefined) next.enableShortcuts = enableShortcuts;
  const autoSavePrompts = booleanValue(value.auto_save_prompts);
  if (autoSavePrompts !== undefined) next.auto_save_prompts = autoSavePrompts;
  const semanticAutoSave = booleanValue(value.semantic_auto_save);
  if (semanticAutoSave !== undefined) next.semantic_auto_save = semanticAutoSave;
  const seenAutosaveTip = booleanValue(value.seen_autosave_tip);
  if (seenAutosaveTip !== undefined) next.seen_autosave_tip = seenAutosaveTip;
  const enableSemanticCache = booleanValue(value.enable_semantic_cache);
  if (enableSemanticCache !== undefined) {
    next.enable_semantic_cache = enableSemanticCache;
  }
  const webFallbackEnabled = booleanValue(value.web_fallback_enabled);
  if (webFallbackEnabled !== undefined) {
    next.web_fallback_enabled = webFallbackEnabled;
  }
  const enableExternalApis = booleanValue(value.enable_external_apis);
  if (enableExternalApis !== undefined) {
    next.enable_external_apis = enableExternalApis;
  }
  const enableWorkerRouting = booleanValue(value.enable_worker_routing);
  if (enableWorkerRouting !== undefined) {
    next.enable_worker_routing = enableWorkerRouting;
  }
  const enableSubconscious = booleanValue(value.enable_subconscious);
  if (enableSubconscious !== undefined) {
    next.enable_subconscious = enableSubconscious;
  }
  if (typeof value.subconscious_batch_size === "string") {
    const batchSize = Number(value.subconscious_batch_size);
    if (
      SUBCONSCIOUS_BATCH_SIZES.includes(
        batchSize as (typeof SUBCONSCIOUS_BATCH_SIZES)[number],
      )
    ) {
      next.subconscious_batch_size = batchSize as SubconsciousBatchSize;
    }
  }
  return next;
}

export function settingsRecord(value: unknown): value is Record<string, string> {
  return isRecord(value) && Object.values(value).every((item) => typeof item === "string");
}
