import { COMBOS, type ComboPreset, type HardwareTier, type WorkerAssignment } from "@/data/combos.ts";

const WORKER_KEYS = [
  "supervisor",
  "router",
  "architect",
  "judge",
  "scout",
  "librarian",
  "scribe",
] as const satisfies readonly (keyof WorkerAssignment)[];

export function detectHardwareTier(vramGb: number | null): HardwareTier {
  if (vramGb === null || !Number.isFinite(vramGb) || vramGb <= 0) return "cpu";
  if (vramGb < 6) return "4gb";
  if (vramGb < 8) return "6gb";
  if (vramGb < 12) return "8gb";
  if (vramGb < 16) return "12gb";
  return "16gb";
}

export function getCombosForTier(tier: HardwareTier): ComboPreset[] {
  return COMBOS.filter((combo) => combo.tier === tier);
}

export function getComboById(id: string): ComboPreset | undefined {
  return COMBOS.find((combo) => combo.id === id);
}

function normalizedModel(model: string): string {
  return model.trim().toLocaleLowerCase().replace(/:latest$/, "");
}

function isInstalled(model: string, installedModels: Set<string>): boolean {
  const normalized = normalizedModel(model);
  return (
    installedModels.has(normalized) ||
    installedModels.has(`${normalized}:latest`)
  );
}

// Scribe is intentionally excluded: faster-whisper auto-downloads on the first
// audio request, so it never blocks a combo from being applied.
const COMBO_BLOCKING_WORKERS = [
  "supervisor",
  "router",
  "architect",
  "judge",
  "scout",
  "librarian",
] as const satisfies readonly (keyof WorkerAssignment)[];

export function getInstalledStatus(
  combo: ComboPreset,
  installedModels: string[],
): { installed: number; total: number; missing: string[] } {
  const installedSet = new Set(installedModels.map(normalizedModel));
  const missing: string[] = [];
  let installed = 0;
  for (const worker of COMBO_BLOCKING_WORKERS) {
    const model = combo.workers[worker];
    if (!model) continue;
    if (isInstalled(model, installedSet)) {
      installed += 1;
    } else {
      missing.push(model);
    }
  }
  // Scribe counts as installed for the badge because it auto-downloads.
  if (combo.workers.scribe) installed += 1;
  const total =
    COMBO_BLOCKING_WORKERS.filter((worker) => combo.workers[worker]).length +
    (combo.workers.scribe ? 1 : 0);
  return { installed, total, missing };
}

export function matchesCurrentConfig(
  combo: ComboPreset,
  currentWorkers: WorkerAssignment,
): boolean {
  return WORKER_KEYS.every(
    (worker) =>
      (combo.workers[worker] ?? "").trim() ===
      (currentWorkers[worker] ?? "").trim(),
  );
}
