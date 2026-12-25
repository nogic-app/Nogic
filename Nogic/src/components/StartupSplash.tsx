import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import logoLight from "@/assets/logo-light.png";
import logoDark from "@/assets/logo-dark.png";

/** Milliseconds for the bar to travel from 0% to its holding position. */
const FILL_DURATION_MS = 2000;
/** Where the bar rests while the sidecar is still booting. */
const HOLDING_PERCENT = 90;
const TICK_MS = 50;

/**
 * Shown while the sidecar unpacks and the first-run decision is read from
 * SQLite. The workspace must stay unmounted in this state: rendering it early
 * makes the Welcome screen flash at a first-time user before the wizard.
 *
 * The bar fills from 0% to 90% over two seconds while the engine boots, then
 * jumps to 100% the moment the boot ping receives its `pong`.
 */
export function StartupSplash({ ready = false }: { ready?: boolean }) {
  const { t } = useTranslation();
  const [progress, setProgress] = useState(0);

  useEffect(() => {
    const startedAt = Date.now();
    const timer = window.setInterval(() => {
      const elapsed = Date.now() - startedAt;
      if (elapsed >= FILL_DURATION_MS) {
        setProgress(HOLDING_PERCENT);
        window.clearInterval(timer);
        return;
      }
      setProgress(Math.round((elapsed / FILL_DURATION_MS) * HOLDING_PERCENT));
    }, TICK_MS);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (ready) setProgress(100);
  }, [ready]);

  return (
    <section
      aria-label={t("startup.startingEngine")}
      aria-busy="true"
      className="relative flex h-full w-full flex-col items-center justify-center bg-[var(--bg)]"
    >
      <img src={logoLight} alt="Nogic" className="mb-4 h-16 w-auto dark:hidden" />
      <img
        src={logoDark}
        alt="Nogic"
        className="mb-4 hidden h-16 w-auto dark:block"
      />
      <div
        role="progressbar"
        aria-label={t("startup.startingEngine")}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={progress}
        className="h-1 w-64 overflow-hidden rounded-full bg-[var(--border)]"
      >
        <div
          className="h-full bg-[var(--accent)] transition-all duration-300 ease-out"
          style={{ width: `${progress}%` }}
        />
      </div>
      <p role="status" className="mt-3 text-sm text-[var(--text-secondary)]">
        {t("startup.startingEngine")}
      </p>
      <p className="absolute bottom-8 text-xs text-[var(--text-tertiary)]">
        {t("startup.localDisclaimer")}
      </p>
    </section>
  );
}
