import { MODEL_CATALOG } from "@/data/modelSuggestions.ts";

const WHISPER_MODEL_NAMES = new Set(
  MODEL_CATALOG.filter((model) => model.types.includes("whisper")).map(
    (model) => model.name,
  ),
);

export function isWhisperModelName(modelName: string): boolean {
  return WHISPER_MODEL_NAMES.has(modelName);
}

export function isModelInstalled(
  catalogModel: unknown,
  installedModels: readonly unknown[] | null | undefined,
): boolean {
  if (!Array.isArray(installedModels) || installedModels.length === 0) {
    return false;
  }

  const getName = (model: unknown): string => {
    if (typeof model === "string") return model;
    if (!isRecord(model)) return "";
    if (typeof model.name === "string") return model.name;
    return typeof model.model === "string" ? model.model : "";
  };
  const catNameRaw = getName(catalogModel).toLowerCase().trim();
  if (!catNameRaw) return false;
  const catName = catNameRaw.includes(":")
    ? catNameRaw
    : `${catNameRaw}:latest`;

  return installedModels.some((installed) => {
    const instNameRaw = getName(installed).toLowerCase().trim();
    if (!instNameRaw) return false;
    const instName = instNameRaw.includes(":")
      ? instNameRaw
      : `${instNameRaw}:latest`;
    return catName === instName;
  });
}

export function parseInstalledModelNames(value: unknown): string[] | null {
  if (!Array.isArray(value)) return null;

  const names: string[] = [];
  for (const model of value) {
    let name: unknown;
    if (typeof model === "string") {
      name = model;
    } else if (isRecord(model)) {
      name = typeof model.name === "string" ? model.name : model.model;
    }
    if (typeof name !== "string") return null;
    const trimmedName = name.trim();
    if (trimmedName) names.push(trimmedName);
  }
  return names;
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
