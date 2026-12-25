/** Shared settings types, defaults, and validation allow-lists. */

export type Theme = "system" | "light" | "dark";

/** Bundled OFL faces offered in Settings → General. */
export const UI_FONT_OPTIONS = [
  "Instrument Sans",
  "Inter",
  "Plus Jakarta Sans",
  "Outfit",
] as const;

export const DEFAULT_UI_FONT = "Instrument Sans";

/** Q&A pairs the Subconscious may generate in a single idle cycle. */
export const SUBCONSCIOUS_BATCH_SIZES = [5, 10, 20] as const;

export type SubconsciousBatchSize = (typeof SUBCONSCIOUS_BATCH_SIZES)[number];

export type WorkerModelSettingKey =
  | "worker_router_model"
  | "worker_librarian_model"
  | "worker_architect_model"
  | "worker_judge_model"
  | "worker_scout_model"
  | "worker_scribe_model";

export interface Settings {
  /** "system" follows the Windows theme; light/dark pin the choice. */
  theme: Theme;
  /** When false, the Sources footer is hidden beneath assistant answers. */
  showSources: boolean;
  /** When true, Enter sends and Shift+Enter adds a line; otherwise Ctrl+Enter sends. */
  sendWithEnter: boolean;
  /** Name used in the welcome greeting. */
  userName: string;
  /** Whether global keyboard shortcuts are active. */
  enableShortcuts: boolean;
  /** Interface language label selected in General settings. */
  language: string;
  /** Place used when a weather or site request does not name a city. */
  default_location: string;
  /** ISO 3166-1 alpha-2 region code, or "" if not set. */
  default_region: string;
  /** Free-text working city, or "" if not set. */
  default_city: string;
  /** Bundled UI typeface selected in General settings. */
  ui_font: string;
  /** Ollama model used for new chats; null until the user chooses one. */
  activeModel: string | null;
  /** Sampling temperature used for chat responses. */
  temperature: number;
  /** Maximum number of context tokens sent to the model. */
  contextWindow: number;
  /** How long Ollama keeps the active model loaded in memory. */
  modelKeepAlive: string;
  /** Optional custom system persona. */
  persona: string;
  /** Latest release notes version acknowledged by the user. */
  seen_version?: string;
  /** Automatically save prompts repeated in recent chat history. */
  auto_save_prompts: boolean;
  /** Use Ollama embeddings to detect semantically similar prompts. */
  semantic_auto_save: boolean;
  /** Whether the user dismissed the prompt auto-save notice. */
  seen_autosave_tip: boolean;
  /** Use semantic similarity to answer repeated chat questions from cache. */
  enable_semantic_cache: boolean;
  /** Allow web search when a law or plant is missing from local data. */
  web_fallback_enabled: boolean;
  /** Backward-compatible setting; external API requests are relevance-gated. */
  enable_external_apis: boolean;
  worker_router_model: string;
  worker_librarian_model: string;
  worker_architect_model: string;
  worker_judge_model: string;
  worker_scout_model: string;
  worker_scribe_model: string;
  enable_worker_routing: boolean;
  /** Whether the idle Subconscious worker may synthesize new knowledge. */
  enable_subconscious: boolean;
  /** Q&A pairs generated per Subconscious cycle. */
  subconscious_batch_size: SubconsciousBatchSize;
}

export const DEFAULT_SETTINGS: Settings = {
  theme: "system",
  showSources: true,
  sendWithEnter: true,
  userName: "",
  enableShortcuts: true,
  language: "English",
  default_location: "",
  default_region: "",
  default_city: "",
  ui_font: DEFAULT_UI_FONT,
  activeModel: null,
  temperature: 0.1,
  contextWindow: 4096,
  modelKeepAlive: "5m",
  persona: "",
  seen_version: undefined,
  auto_save_prompts: true,
  semantic_auto_save: true,
  seen_autosave_tip: false,
  enable_semantic_cache: true,
  web_fallback_enabled: true,
  enable_external_apis: true,
  worker_router_model: "qwen3:1.7b",
  worker_librarian_model: "nomic-embed-text",
  worker_architect_model: "qwen2.5-coder:7b",
  worker_judge_model: "qwen3:4b",
  worker_scout_model: "lfm3-vl:2b",
  worker_scribe_model: "base",
  enable_worker_routing: true,
  enable_subconscious: true,
  subconscious_batch_size: 5,
};

export const LANGUAGE_OPTIONS = [
  { code: "en", label: "English", group: "common" },
  { code: "fr", label: "Français", group: "common" },
  { code: "ar", label: "العربية", group: "common" },
  { code: "es", label: "Español", group: "common" },
  { code: "pt", label: "Português", group: "common" },
  { code: "zh", label: "简体中文", group: "asian" },
  { code: "de", label: "Deutsch", group: "european" },
  { code: "tr", label: "Türkçe", group: "middleEastern" },
  { code: "ru", label: "Русский", group: "european" },
  { code: "it", label: "Italiano", group: "european" },
  { code: "id", label: "Bahasa Indonesia", group: "asian" },
  { code: "hi", label: "हिन्दी", group: "asian" },
  { code: "fa", label: "فارسی", group: "middleEastern" },
  { code: "ja", label: "日本語", group: "asian" },
  { code: "ko", label: "한국어", group: "asian" },
  { code: "nl", label: "Nederlands", group: "european" },
  { code: "pl", label: "Polski", group: "european" },
  { code: "vi", label: "Tiếng Việt", group: "asian" },
] as const;

export const LANGUAGE_GROUPS = [
  "common",
  "european",
  "asian",
  "middleEastern",
] as const;

/** Map UI language labels to locale codes. */
export const LANG_MAP: Record<string, string> = Object.fromEntries(
  LANGUAGE_OPTIONS.map(({ label, code }) => [label, code]),
);

export const THEMES: ReadonlyArray<Theme> = ["system", "light", "dark"];
export const CONTEXT_WINDOWS = [2048, 4096, 8192, 16384] as const;
export const MODEL_KEEP_ALIVE_VALUES = ["5m", "30m", "1h", "-1", "0"] as const;
