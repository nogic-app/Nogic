export interface SelectedFile {
  path: string;
  name: string;
  size: number;
}

export type UploadStatus = "idle" | "selected" | "saved" | "cancelled";
export type CountrySelection = "MA" | "FR" | "US" | "EU" | "UK" | "OTHER";

export const NAME_PLACEHOLDER_KEYS: Record<CountrySelection, string> = {
  MA: "lawUpload.namePlaceholderDefault",
  FR: "lawUpload.namePlaceholderFrance",
  US: "lawUpload.namePlaceholderUnitedStates",
  EU: "lawUpload.namePlaceholderEuropeanUnion",
  UK: "lawUpload.namePlaceholderUnitedKingdom",
  OTHER: "lawUpload.namePlaceholderOther",
};

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "Unknown size";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function errorMessage(error: unknown): string {
  if (isRecord(error) && typeof error.userMessage === "string") {
    return error.userMessage;
  }
  return error instanceof Error ? error.message : String(error);
}
