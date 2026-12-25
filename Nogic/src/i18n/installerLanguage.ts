import { appDataDir, join } from "@tauri-apps/api/path";
import { exists, readTextFile, remove } from "@tauri-apps/plugin-fs";
import i18n from "../i18n.ts";
import { requestSidecar } from "../sidecarRequest.ts";

const INSTALLER_LANGUAGES: Record<string, { code: string; label: string }> = {
  en: { code: "en", label: "English" },
  fr: { code: "fr", label: "Français" },
  ar: { code: "ar", label: "العربية" },
  es: { code: "es", label: "Español" },
  pt: { code: "pt", label: "Português" },
};

function isSuccessfulSave(value: unknown): value is { success: true } {
  return (
    typeof value === "object" &&
    value !== null &&
    "success" in value &&
    value.success === true
  );
}

/** Applies and persists the NSIS language handoff once, then removes its file. */
export async function applyInstallerLanguage(): Promise<string | undefined> {
  const languagePath = await join(await appDataDir(), "installer_language.txt");
  if (!(await exists(languagePath))) return undefined;

  const code = (await readTextFile(languagePath)).trim();
  const language = INSTALLER_LANGUAGES[code];
  if (!language) {
    throw new Error(`Unsupported installer language code: ${code}`);
  }

  await i18n.changeLanguage(language.code);
  await requestSidecar(
    "save_setting",
    { key: "language", value: language.label },
    isSuccessfulSave,
  );
  await remove(languagePath);
  return language.label;
}
