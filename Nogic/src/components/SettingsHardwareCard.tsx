import { RefreshCw } from "lucide-react";
import { useTranslation } from "react-i18next";
import { ErrorSurface } from "@/components/ErrorSurface.tsx";
import type { ErrorPayload } from "@/types/errors.ts";
import type { HardwareInfo } from "@/types/hardware";

interface SettingsHardwareCardProps {
  hardwareInfo: HardwareInfo | null;
  hardwareLoading: boolean;
  hardwareError: ErrorPayload | null;
  onRefreshHardware: () => void;
}

function formatGb(value: number | null | undefined): string {
  return value == null ? "—" : `${value.toFixed(1)} GB`;
}

function hasDetectedHardware(info: HardwareInfo | null): info is HardwareInfo {
  if (!info) return false;
  return Boolean(info.cpu_name.trim() || info.gpu_name) || (info.total_ram_gb ?? 0) > 0;
}

export function SettingsHardwareCard({
  hardwareInfo,
  hardwareLoading,
  hardwareError,
  onRefreshHardware,
}: SettingsHardwareCardProps) {
  const { t } = useTranslation();
  const hardwareDetected = hasDetectedHardware(hardwareInfo);

  return (
    <>
      <section className="mb-4 flex flex-col items-start justify-between gap-4 rounded-xl border border-[var(--border)] bg-[var(--bg-muted)] p-4 sm:flex-row sm:items-center sm:gap-6">
        <h3 className="text-sm font-semibold text-[var(--text-primary)]">
          {t("settings.yourHardware")}
        </h3>
        <div className="flex w-full min-w-0 flex-col gap-4 sm:w-auto sm:flex-1 sm:flex-row sm:items-center sm:justify-end sm:gap-6">
          <div className="flex min-w-0 flex-1 items-center justify-between gap-6 sm:gap-8">
            <div className="min-w-0 flex-1 sm:flex-initial">
              <p className="text-meta text-[var(--text-secondary)]">
                {t("settings.gpu")}
              </p>
              <p className="mt-0.5 truncate font-mono text-sec text-[var(--text-primary)]">
                {hardwareLoading
                  ? t("settings.detectingHardware")
                  : hardwareDetected
                    ? hardwareInfo.gpu_name || t("settings.gpuNotDetected")
                    : t("settings.gpuNotDetected")}
              </p>
            </div>
            <div className="shrink-0">
              <p className="text-meta text-[var(--text-secondary)]">
                {t("settings.vram")}
              </p>
              <p className="mt-0.5 font-mono text-sec text-[var(--text-primary)]">
                {hardwareLoading ? "—" : formatGb(hardwareInfo?.vram_gb)}
              </p>
            </div>
            <div className="shrink-0">
              <p className="text-meta text-[var(--text-secondary)]">
                {t("settings.ram")}
              </p>
              <p className="mt-0.5 font-mono text-sec text-[var(--text-primary)]">
                {hardwareLoading ? "—" : formatGb(hardwareInfo?.total_ram_gb)}
              </p>
            </div>
          </div>
          <button
            type="button"
            aria-label={t("settings.refresh")}
            title={t("settings.refresh")}
            disabled={hardwareLoading}
            onClick={onRefreshHardware}
            className="inline-flex h-8 shrink-0 items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-2.5 text-meta text-[var(--text-secondary)] transition-colors hover:text-[var(--accent)] disabled:text-[var(--text-tertiary)]"
          >
            <RefreshCw
              size={14}
              className={hardwareLoading ? "animate-spin" : ""}
              aria-hidden="true"
            />
            {t("settings.refresh")}
          </button>
        </div>
      </section>
      {hardwareInfo?.detection_warnings.length ? (
        <p className="text-meta italic text-[var(--text-secondary)]">
          {hardwareInfo.detection_warnings.join(" ")}
        </p>
      ) : null}
      {hardwareError ? (
        <ErrorSurface payload={hardwareError} onRetry={onRefreshHardware} />
      ) : null}
    </>
  );
}
