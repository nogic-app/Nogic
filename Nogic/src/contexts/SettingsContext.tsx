import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import i18n from "../i18n.ts";
import { message } from "@tauri-apps/plugin-dialog";
import { requestSidecar } from "../sidecarRequest.ts";
import { applyInstallerLanguage } from "../i18n/installerLanguage.ts";
import {
  DEFAULT_SETTINGS,
  LANG_MAP,
  type Settings,
  type SubconsciousBatchSize,
  type Theme,
  type WorkerModelSettingKey,
} from "./settingsSchema.ts";
import { settingsRecord, storedSettings } from "./settingsStorage.ts";

export type { Settings, SubconsciousBatchSize, Theme } from "./settingsSchema.ts";
export { DEFAULT_UI_FONT, UI_FONT_OPTIONS, SUBCONSCIOUS_BATCH_SIZES } from "./settingsSchema.ts";

interface SettingsContextValue extends Settings {
  setTheme: (theme: Theme) => void;
  setShowSources: (showSources: boolean) => void;
  setSendWithEnter: (sendWithEnter: boolean) => void;
  setUserName: (userName: string) => void;
  setEnableShortcuts: (enableShortcuts: boolean) => void;
  setLanguage: (language: string) => void;
  setDefaultLocation: (location: string) => void;
  setDefaultRegion: (region: string) => void;
  setDefaultCity: (city: string) => void;
  setUiFont: (uiFont: string) => void;
  setActiveModel: (model: string | null) => void;
  setWorkerModel: (key: WorkerModelSettingKey, model: string) => void;
  setTemperature: (temperature: number) => void;
  setContextWindow: (contextWindow: number) => void;
  setModelKeepAlive: (modelKeepAlive: string) => void;
  setPersona: (persona: string) => void;
  setSeenVersion: (version: string) => void;
  setAutoSavePrompts: (enabled: boolean) => void;
  setSemanticAutoSave: (enabled: boolean) => void;
  setSeenAutosaveTip: (seen: boolean) => void;
  setEnableSemanticCache: (enabled: boolean) => void;
  setWebFallbackEnabled: (enabled: boolean) => void;
  setEnableExternalApis: (enabled: boolean) => void;
  setWorkerRouterModel: (model: string) => void;
  setEnableWorkerRouting: (enabled: boolean) => void;
  setEnableSubconscious: (enabled: boolean) => void;
  setSubconsciousBatchSize: (size: SubconsciousBatchSize) => void;
  settingsLoaded: boolean;
}

const SettingsContext = createContext<SettingsContextValue | null>(null);

function isSuccessfulAction(value: unknown): value is { success: true } {
  return (
    typeof value === "object" &&
    value !== null &&
    "success" in value &&
    value.success === true
  );
}

/**
 * Holds the app-wide General settings. SQLite is the durable store: values are
 * loaded on mount and every change is written through `save_setting`.
 */
export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);
  const [settingsLoaded, setSettingsLoaded] = useState(false);
  const settingSaveVersions = useRef(new Map<keyof Settings, number>());

  useEffect(() => {
    let cancelled = false;
    void requestSidecar("get_settings", {}, settingsRecord)
      .then(async (stored) => {
        let installerLanguage: string | undefined;
        try {
          installerLanguage = await applyInstallerLanguage();
        } catch (error: unknown) {
          console.error("Could not apply the installer language.", error);
        }
        if (cancelled) return;
        setSettings((current) => ({
          ...current,
          ...storedSettings(stored),
          default_region:
            typeof stored.default_region === "string"
              ? stored.default_region
              : current.default_region,
          default_city:
            typeof stored.default_city === "string"
              ? stored.default_city
              : current.default_city,
          ...(installerLanguage ? { language: installerLanguage } : {}),
        }));
        setSettingsLoaded(true);
      })
      .catch((error: unknown) => {
        console.error("Could not load the saved settings.", error);
        setSettingsLoaded(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const updateSetting = useCallback(
    <K extends keyof Settings>(key: K, value: Settings[K]) => {
      const previousValue = settings[key];
      setSettings((current) => ({ ...current, [key]: value }));
      const requestVersion = (settingSaveVersions.current.get(key) ?? 0) + 1;
      settingSaveVersions.current.set(key, requestVersion);
      void requestSidecar("save_setting", {
        key,
        value: String(value),
      }).catch(async (error: unknown) => {
        console.error(`Could not save the ${String(key)} setting.`, error);
        if (settingSaveVersions.current.get(key) !== requestVersion) return;
        setSettings((current) =>
          current[key] === value
            ? { ...current, [key]: previousValue }
            : current,
        );
        await message("Failed to save setting. Please restart the app.", {
          title: "Error",
          kind: "error",
        });
      });
    },
    [settings],
  );

  // Model choices are nullable. An empty value clears the stored preference so
  // the app falls back to the first installed model instead of a stale name.
  const updateModelSetting = useCallback(
    (key: "activeModel", value: string | null) => {
      const model = value?.trim() ? value.trim() : null;
      setSettings((current) => ({ ...current, [key]: model }));
      const saveModel = requestSidecar("save_setting", {
        key,
        value: model ?? "",
      });
      const saveSupervisor = key === "activeModel"
        ? requestSidecar("save_setting", {
            key: "worker_supervisor_model",
            value: model ?? "",
          })
        : Promise.resolve();
      void Promise.all([saveModel, saveSupervisor]).catch((error: unknown) => {
        console.error(`Could not save the ${key} setting.`, error);
      });
    },
    [],
  );

  const updateWorkerModel = useCallback(
    (key: WorkerModelSettingKey, model: string) => {
      const librarianChanged =
        key === "worker_librarian_model" &&
        settings.worker_librarian_model !== model;
      setSettings((current) => ({ ...current, [key]: model }));
      void requestSidecar("save_setting", { key, value: model })
        .then(async () => {
          if (librarianChanged) {
            try {
              await requestSidecar(
                "clear_semantic_cache",
                {},
                isSuccessfulAction,
              );
            } catch (error: unknown) {
              console.error(
                "Could not clear semantic cache after changing the Librarian model.",
                error,
              );
            }
          }
        })
        .catch((error: unknown) => {
          console.error(`Could not save the ${key} setting.`, error);
        });
    },
    [settings.worker_librarian_model],
  );

  // Apply the effective theme to <html> so Tailwind's `dark:` variants and the
  // token overrides in tokens.css switch together. "system" keeps following
  // the OS while the app is open.
  useEffect(() => {
    const root = document.documentElement;
    const query = window.matchMedia("(prefers-color-scheme: dark)");

    const apply = () => {
      const isDark =
        settings.theme === "dark" ||
        (settings.theme === "system" && query.matches);
      root.classList.toggle("dark", isDark);
    };

    apply();
    if (settings.theme !== "system") return;

    query.addEventListener("change", apply);
    return () => query.removeEventListener("change", apply);
  }, [settings.theme]);

  // Push the selected UI face into the CSS variable used by the root rule.
  // Keep the generic stack so an unbundled face still falls back calmly.
  useEffect(() => {
    document.documentElement.style.setProperty(
      "--font-ui",
      `${settings.ui_font}, system-ui, -apple-system, sans-serif`,
    );
  }, [settings.ui_font]);

  // Apply language and RTL direction when language changes.
  useEffect(() => {
    const locale = LANG_MAP[settings.language] ?? "en";
    i18n.changeLanguage(locale);

    const root = document.documentElement;
    const isRtl = locale === "ar" || locale === "fa";
    root.lang = locale;
    root.dir = isRtl ? "rtl" : "ltr";
    root.classList.toggle("rtl", isRtl);
  }, [settings.language]);

  const value = useMemo<SettingsContextValue>(
    () => ({
      ...settings,
      setTheme: (theme) => updateSetting("theme", theme),
      setShowSources: (showSources) => updateSetting("showSources", showSources),
      setSendWithEnter: (sendWithEnter) =>
        updateSetting("sendWithEnter", sendWithEnter),
      setUserName: (userName) => updateSetting("userName", userName),
      setEnableShortcuts: (enableShortcuts) =>
        updateSetting("enableShortcuts", enableShortcuts),
      setLanguage: (language) => updateSetting("language", language),
      setDefaultLocation: (location) =>
        updateSetting("default_location", location),
      setDefaultRegion: (region) => updateSetting("default_region", region),
      setDefaultCity: (city) => updateSetting("default_city", city),
      setUiFont: (uiFont) => updateSetting("ui_font", uiFont),
      setActiveModel: (model) => updateModelSetting("activeModel", model),
      setWorkerModel: updateWorkerModel,
      setTemperature: (temperature) => updateSetting("temperature", temperature),
      setContextWindow: (contextWindow) =>
        updateSetting("contextWindow", contextWindow),
      setModelKeepAlive: (modelKeepAlive) =>
        updateSetting("modelKeepAlive", modelKeepAlive),
      setPersona: (persona) => updateSetting("persona", persona),
      setSeenVersion: (version) => updateSetting("seen_version", version),
      setAutoSavePrompts: (enabled) =>
        updateSetting("auto_save_prompts", enabled),
      setSemanticAutoSave: (enabled) =>
        updateSetting("semantic_auto_save", enabled),
      setSeenAutosaveTip: (seen) => updateSetting("seen_autosave_tip", seen),
      setEnableSemanticCache: (enabled) =>
        updateSetting("enable_semantic_cache", enabled),
      setWebFallbackEnabled: (enabled) =>
        updateSetting("web_fallback_enabled", enabled),
      setEnableExternalApis: (enabled) =>
        updateSetting("enable_external_apis", enabled),
      setWorkerRouterModel: (model) =>
        updateSetting("worker_router_model", model),
      setEnableWorkerRouting: (enabled) =>
        updateSetting("enable_worker_routing", enabled),
      setEnableSubconscious: (enabled) =>
        updateSetting("enable_subconscious", enabled),
      setSubconsciousBatchSize: (size) =>
        updateSetting("subconscious_batch_size", size),
      settingsLoaded,
    }),
    [
      settings,
      settingsLoaded,
      updateSetting,
      updateModelSetting,
      updateWorkerModel,
    ],
  );

  return (
    <SettingsContext.Provider value={value}>
      {children}
    </SettingsContext.Provider>
  );
}

export function useSettings(): SettingsContextValue {
  const context = useContext(SettingsContext);
  if (!context) {
    throw new Error("useSettings must be used inside a SettingsProvider.");
  }
  return context;
}
