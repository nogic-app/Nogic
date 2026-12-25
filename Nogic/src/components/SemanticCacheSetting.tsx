import { useTranslation } from "react-i18next";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { useInstalledModels } from "@/hooks/useInstalledModels.ts";
import { isModelInstalled } from "@/modelSettingsUtils.ts";
import { SettingsToggle } from "./SettingsToggle.tsx";

interface SemanticCacheSettingProps {
  busy: boolean;
  toast: string | null;
  error: string | null;
  onClear: () => void;
}

export function SemanticCacheSetting({
  busy,
  toast,
  error,
  onClear,
}: SemanticCacheSettingProps) {
  const { t } = useTranslation();
  const {
    enable_semantic_cache,
    setEnableSemanticCache,
    settingsLoaded,
    worker_librarian_model,
  } = useSettings();
  const installedModels = useInstalledModels(true);
  const modelName = worker_librarian_model.trim();
  const librarianInstalled =
    modelName !== "" &&
    modelName.toLowerCase() !== "none" &&
    isModelInstalled(modelName, installedModels);

  return (
    <>
      <div className="border-b border-[var(--border)] pb-3">
        <SettingsToggle
          label={t("settings.semanticResponseCache")}
          description={t("settings.semanticResponseCacheDescription")}
          checked={enable_semantic_cache}
          onChange={setEnableSemanticCache}
          disabled={!settingsLoaded}
        />
        {enable_semantic_cache && !librarianInstalled ? (
          <p className="mb-2 text-meta text-[var(--warning)]">
            {t("settings.semanticCacheLibrarianWarning")}
          </p>
        ) : null}
        <div className="flex justify-end">
          <button
            type="button"
            disabled={busy}
            onClick={onClear}
            className="rounded-lg border border-[var(--border-strong)] bg-transparent px-4 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)] disabled:cursor-not-allowed disabled:opacity-40"
          >
            {t("settings.clearCache")}
          </button>
        </div>
      </div>
      {toast ? (
        <p
          role="status"
          className="mt-3 rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sec text-[var(--text-primary)]"
        >
          {toast}
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="mt-3 text-meta text-[var(--danger)]">
          {error}
        </p>
      ) : null}
    </>
  );
}
