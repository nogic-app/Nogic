import { ChevronDown } from "lucide-react";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { useTranslation } from "react-i18next";

export function ModelBehaviorSettings() {
  const { t } = useTranslation();
  const {
    temperature,
    contextWindow,
    modelKeepAlive,
    setTemperature,
    setContextWindow,
    setModelKeepAlive,
  } = useSettings();

  return (
    <section>
      <h3 className="mt-6 mb-2 text-sm font-semibold text-[var(--text-primary)]">
        {t("settings.modelBehavior")}
      </h3>
      <div className="mt-3 flex flex-col w-full">
        <div className="flex items-center justify-between py-4 border-b border-[var(--border)] w-full">
          <div className="flex flex-col pr-6 flex-1">
            <label
              htmlFor="settings-temperature"
              className="text-sm font-medium text-[var(--text-primary)]"
            >
              {t("settings.temperature")}
            </label>
            <p className="mt-0.5 text-sec text-[var(--text-secondary)]">
              {t("modelBehavior.temperatureDesc")}
            </p>
          </div>
          <div className="w-56 flex-shrink-0 flex items-center gap-3">
            <output
              htmlFor="settings-temperature"
              className="w-8 flex-shrink-0 text-right font-mono text-xs text-[var(--text-secondary)]"
            >
              {temperature.toFixed(1)}
            </output>
            <input
              id="settings-temperature"
              type="range"
              min="0"
              max="1"
              step="0.1"
              value={temperature}
              onChange={(event) => setTemperature(Number(event.target.value))}
              className="min-w-0 w-full accent-[var(--fill)]"
            />
          </div>
        </div>
        <div className="flex items-center justify-between py-4 border-b border-[var(--border)] w-full">
          <div className="flex flex-col pr-6 flex-1">
            <label
              htmlFor="settings-context-window"
              className="text-sm font-medium text-[var(--text-primary)]"
            >
              {t("settings.contextWindow")}
            </label>
            <p className="mt-0.5 text-sec text-[var(--text-secondary)]">
              {t("modelBehavior.contextWindowDesc")}
            </p>
          </div>
          <div className="relative w-56 flex-shrink-0 flex items-center gap-3">
            <select
              id="settings-context-window"
              value={contextWindow}
              onChange={(event) => setContextWindow(Number(event.target.value))}
              className="w-full min-w-[200px] appearance-none rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 pe-9 text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent)]"
            >
              {[2048, 4096, 8192, 16384].map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
            <ChevronDown
              size={16}
              aria-hidden="true"
              className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[var(--text-secondary)]"
            />
          </div>
        </div>
        <div className="flex items-center justify-between py-4 border-b border-[var(--border)] w-full">
          <div className="flex flex-col pr-6 flex-1">
            <label
              htmlFor="settings-model-keep-alive"
              className="text-sm font-medium text-[var(--text-primary)]"
            >
              {t("settings.keepModelInMemory")}
            </label>
            <p className="mt-0.5 text-sec text-[var(--text-secondary)]">
              {t("modelBehavior.keepInMemoryDesc")}
            </p>
          </div>
          <div className="relative w-56 flex-shrink-0 flex items-center gap-3">
            <select
              id="settings-model-keep-alive"
              value={modelKeepAlive}
              onChange={(event) => setModelKeepAlive(event.target.value)}
              className="w-full min-w-[200px] appearance-none rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 pe-9 text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent)]"
            >
              <option value="5m">{t("modelBehavior.keepAliveDefault5m")}</option>
              <option value="30m">30m</option>
              <option value="1h">1h</option>
              <option value="-1">{t("modelBehavior.keepAliveForever")}</option>
              <option value="0">{t("modelBehavior.unloadImmediately")}</option>
            </select>
            <ChevronDown
              size={16}
              aria-hidden="true"
              className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[var(--text-secondary)]"
            />
          </div>
        </div>
      </div>
    </section>
  );
}
