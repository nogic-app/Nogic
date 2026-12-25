import { useTranslation } from "react-i18next";
import {
  SUBCONSCIOUS_BATCH_SIZES,
  useSettings,
  type SubconsciousBatchSize,
} from "@/contexts/SettingsContext.tsx";
import { SettingsToggle } from "./SettingsToggle.tsx";

/**
 * Settings → General → Nogic Brain: the two SQLite-backed controls for the
 * idle Subconscious worker (`enable_subconscious`, `subconscious_batch_size`).
 */
export function SettingsNogicBrain() {
  const { t } = useTranslation();
  const {
    enable_subconscious,
    setEnableSubconscious,
    subconscious_batch_size,
    setSubconsciousBatchSize,
    settingsLoaded,
  } = useSettings();

  return (
    <section className="mt-6">
      <h3 className="mb-2 text-sm font-semibold text-[var(--text-primary)]">
        {t("settings.nogicBrain")}
      </h3>
      <p className="mb-3 text-sm text-[var(--text-secondary)]">
        {t("settings.nogicBrainDescription")}
      </p>
      <div className="divide-y divide-[var(--border)] border-y border-[var(--border)]">
        <SettingsToggle
          label={t("settings.enableBackgroundLearning")}
          description={t(
            "settings.enableBackgroundLearningDescription",
          )}
          checked={enable_subconscious}
          onChange={setEnableSubconscious}
        />
        <div className="py-3">
          <label
            htmlFor="settings-subconscious-batch"
            className="block text-body text-[var(--text-primary)]"
          >
            {t("settings.subconsciousBatchSize")}
          </label>
          <select
            id="settings-subconscious-batch"
            value={String(subconscious_batch_size)}
            disabled={!settingsLoaded || !enable_subconscious}
            onChange={(event) =>
              setSubconsciousBatchSize(
                Number(event.target.value) as SubconsciousBatchSize,
              )
            }
            className="mt-2 w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sm text-[var(--text-primary)] transition-colors focus:border-[var(--accent)] focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
          >
            {SUBCONSCIOUS_BATCH_SIZES.map((size) => (
              <option key={size} value={String(size)}>
                {size}
              </option>
            ))}
          </select>
        </div>
      </div>
    </section>
  );
}
