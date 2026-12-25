import { useEffect, useState } from "react";
import { RotateCw } from "lucide-react";
import { relaunch } from "@tauri-apps/plugin-process";
import {
  ask,
  message,
  open as openDialog,
  save as saveDialog,
} from "@tauri-apps/plugin-dialog";
import { Button } from "./ui/button.tsx";
import { FactoryResetModal } from "./FactoryResetModal.tsx";
import { appDataDir, join } from "@tauri-apps/api/path";
import { openPath } from "@tauri-apps/plugin-opener";
import { useTranslation } from "react-i18next";
import { TesseractRequirement } from "./TesseractRequirement.tsx";
import { AutomaticBackupSetting } from "./AutomaticBackupSetting.tsx";
import { WebFallbackSetting } from "./WebFallbackSetting.tsx";
import { requestSidecar } from "../sidecarRequest.ts";
import { SemanticCacheSetting } from "./SemanticCacheSetting.tsx";
import { SettingsPromptIntelligence } from "./SettingsPromptIntelligence.tsx";

function isSuccessfulAction(value: unknown): value is { success: true } {
  return (
    typeof value === "object" &&
    value !== null &&
    "success" in value &&
    value.success === true
  );
}

const COMMANDS: ReadonlyArray<{ command: string; descriptionKey: string }> = [
  { command: "/add-law", descriptionKey: "settings.addLawDescription" },
  { command: "/add-plant", descriptionKey: "settings.addPlantDescription" },
  { command: '/plant "<name>"', descriptionKey: "settings.plantLookupDescription" },
  { command: "/help", descriptionKey: "settings.helpDescription" },
];

export function SettingsAdvanced() {
  const { t } = useTranslation();
  const [resetOpen, setResetOpen] = useState(false);
  const [ollamaAddress, setOllamaAddress] = useState("http://localhost:11434");
  const [dataPath, setDataPath] = useState<string>(t("settings.loading"));
  const [databaseBusy, setDatabaseBusy] = useState(false);
  const [databaseToast, setDatabaseToast] = useState<string | null>(null);
  const [databaseError, setDatabaseError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    void (async () => {
      try {
        const path = await appDataDir();
        if (mounted) setDataPath(path);
      } catch {
        if (mounted) setDataPath("Data path unavailable");
      }
    })();
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    if (!databaseToast) return;
    const timeout = window.setTimeout(() => setDatabaseToast(null), 4000);
    return () => window.clearTimeout(timeout);
  }, [databaseToast]);

  const handleDatabaseBackup = async () => {
    setDatabaseError(null);
    const now = new Date();
    const date = [
      now.getFullYear(),
      String(now.getMonth() + 1).padStart(2, "0"),
      String(now.getDate()).padStart(2, "0"),
    ].join("-");
    try {
      const targetPath = await saveDialog({
        defaultPath: `nogic_backup_${date}.db`,
        filters: [{ name: "SQLite database", extensions: ["db"] }],
      });
      if (!targetPath) return;

      setDatabaseBusy(true);
      await requestSidecar(
        "backup_database",
        { target_path: targetPath },
        isSuccessfulAction,
        120000,
      );
      setDatabaseToast(t("settingsAdvanced.backupSuccess"));
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error);
      console.error("Failed to back up the Nogic database.", error);
      setDatabaseError(detail);
    } finally {
      setDatabaseBusy(false);
    }
  };

  const handleDatabaseRestore = async () => {
    setDatabaseError(null);
    try {
      const sourcePath = await openDialog({
        defaultPath: await join(await appDataDir(), "backups"),
        multiple: false,
        directory: false,
        filters: [{ name: "SQLite database", extensions: ["db"] }],
      });
      if (!sourcePath || Array.isArray(sourcePath)) return;
      if (!(await ask(t("settingsAdvanced.restoreConfirm"), {
        title: t("settingsAdvanced.restoreDatabase"),
        kind: "warning",
      }))) {
        return;
      }

      setDatabaseBusy(true);
      await requestSidecar(
        "restore_database",
        { source_path: sourcePath },
        isSuccessfulAction,
        120000,
      );
      await relaunch();
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error);
      console.error("Failed to restore the Nogic database.", error);
      setDatabaseError(detail);
    } finally {
      setDatabaseBusy(false);
    }
  };

  const handleClearSemanticCache = async () => {
    setDatabaseError(null);
    setDatabaseBusy(true);
    try {
      await requestSidecar(
        "clear_semantic_cache",
        {},
        isSuccessfulAction,
      );
      setDatabaseToast(t("settingsAdvanced.cacheCleared"));
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error);
      console.error("Failed to clear the semantic response cache.", error);
      setDatabaseError(detail);
    } finally {
      setDatabaseBusy(false);
    }
  };

  return (
    <div>
      <section>
        <h3 className="mb-2 text-sm font-semibold text-[var(--text-primary)]">
          {t("settings.dataFolder")}
        </h3>
        <p className="mb-3 text-sm text-[var(--text-secondary)]">
          {t("settings.dataFolderDescription")}
        </p>
        <div className="mt-3 flex items-center justify-between gap-3 rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2.5">
          <p className="font-mono text-meta text-[var(--text-secondary)]">
            {dataPath}
          </p>
          <a
            href="#"
            onClick={async (event) => {
              event.preventDefault();
              if (!dataPath || dataPath === t("settings.loading")) {
                return;
              }
              try {
                await openPath(dataPath);
              } catch (error) {
                console.error("Failed to open the data folder.", error);
                await message(
                  t("errors.openDataFolder", { error: String(error) }),
                  { title: "Error", kind: "error" },
                );
              }
            }}
            className="inline-flex h-8 shrink-0 items-center rounded-lg border border-[var(--border-strong)] px-3 text-meta text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)]"
          >
            {t("settings.openFolder")}
          </a>
        </div>
      </section>

      <section>
        <h3 className="mt-6 mb-2 text-sm font-semibold text-[var(--text-primary)]">
          {t("settingsAdvanced.databaseManagement")}
        </h3>
        <p className="mb-3 text-sm text-[var(--text-secondary)]">
          {t("settingsAdvanced.backupDescription")}
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            disabled={databaseBusy}
            onClick={() => void handleDatabaseBackup()}
            className="rounded-lg border border-[var(--border-strong)] bg-transparent px-4 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)] disabled:cursor-not-allowed disabled:opacity-40"
          >
            {databaseBusy ? t("common.working") : t("settingsAdvanced.backupDatabase")}
          </button>
          <button
            type="button"
            disabled={databaseBusy}
            onClick={() => void handleDatabaseRestore()}
            className="rounded-lg border border-[var(--danger)] bg-transparent px-4 py-2 text-sm font-medium text-[var(--danger)] transition-colors hover:bg-[var(--bg-muted)] disabled:cursor-not-allowed disabled:opacity-40"
          >
            {t("settingsAdvanced.restoreDatabase")}
          </button>
        </div>
        <AutomaticBackupSetting />
      </section>

      <section>
        <h3 className="mt-6 mb-2 text-sm font-semibold text-[var(--text-primary)]">
          {t("settings.smartFeatures")}
        </h3>
        <SemanticCacheSetting
          busy={databaseBusy}
          toast={databaseToast}
          error={databaseError}
          onClear={() => void handleClearSemanticCache()}
        />
        <WebFallbackSetting />
      </section>

      <SettingsPromptIntelligence />

      <section>
        <h3 className="mt-6 mb-2 text-sm font-semibold text-[var(--text-primary)]">
          {t("settings.ollamaAddress")}
        </h3>
        <p className="mb-3 text-sm text-[var(--text-secondary)]">
          {t("settings.ollamaAddressDescription")}
        </p>
        <div className="mt-3">
          <input
            type="text"
            value={ollamaAddress}
            onChange={(event) => setOllamaAddress(event.target.value)}
            className="block w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-2 py-1.5 text-sec text-[var(--text-primary)] font-mono outline-none focus:border-[var(--border-strong)] focus:ring-2 focus:ring-[var(--focus)]"
          />
        </div>
      </section>

      <section>
        <h3 className="mt-6 mb-2 text-sm font-semibold text-[var(--text-primary)]">
          {t("settings.commands")}
        </h3>
        <ul className="mt-3 divide-y divide-[var(--border)] border-y border-[var(--border)]">
          {COMMANDS.map((command) => (
            <li key={command.command} className="flex justify-between gap-4 px-0 py-3">
              <span className="font-mono text-sec text-[var(--text-primary)]">
                {command.command}
              </span>
              <p className="min-w-0 text-meta text-[var(--text-secondary)]">
                {t(command.descriptionKey)}
              </p>
            </li>
          ))}
        </ul>
      </section>

      <TesseractRequirement />

      <section className="mt-6">
        <Button
          type="button"
          variant="outline"
          onClick={() => setResetOpen(true)}
          className="h-9 rounded-lg border-[var(--danger)] bg-transparent px-4 text-[var(--danger)] hover:bg-[var(--danger)] hover:text-white"
        >
          <RotateCw size={16} aria-hidden="true" />
          {t("settings.factoryReset")}
        </Button>
      </section>

      <FactoryResetModal open={resetOpen} onClose={() => setResetOpen(false)} />
    </div>
  );
}
