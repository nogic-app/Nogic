import { useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { Button } from "./ui/button.tsx";
import logoLight from "@/assets/logo-light.png";
import logoDark from "@/assets/logo-dark.png";
import { useTranslation } from "react-i18next";

/** Calm full-screen fallback when the sidecar never answers the boot ping. */
export function StartupError() {
  const { t } = useTranslation();
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleCopyDebugInfo = async () => {
    setBusy(true);
    setNotice(null);
    try {
      const payload = {
        app_version: "1.2.0",
        error: "Sidecar failed to start",
        os: navigator.userAgent,
      };
      await navigator.clipboard.writeText(JSON.stringify(payload));
      setNotice(t("startupError.debugCopied"));
    } catch (error) {
      console.error("Could not copy startup debug info.", error);
      setNotice(t("startupError.debugCopyFailed"));
    } finally {
      setBusy(false);
    }
  };

  const handleRestart = async () => {
    setNotice(null);
    try {
      await invoke("restart_app");
    } catch (error) {
      console.error("Could not restart Nogic.", error);
      setNotice(t("startupError.restartFailed"));
    }
  };

  return (
    <section
      aria-label={t("startupError.label")}
      className="flex h-full w-full flex-col items-center justify-center gap-6 bg-[var(--bg)] px-6 text-center"
    >
      <img
        src={logoLight}
        alt=""
        aria-hidden="true"
        className="h-12 w-auto dark:hidden"
      />
      <img
        src={logoDark}
        alt=""
        aria-hidden="true"
        className="hidden h-12 w-auto dark:block"
      />
      <div className="max-w-[48ch] space-y-2">
        <h1 className="text-title font-medium text-[var(--text-primary)]">
          {t("startupError.title")}
        </h1>
        <p className="text-sec text-[var(--text-secondary)]">
          {t("startupError.recoveryHint")}
        </p>
      </div>
      <div className="flex flex-wrap items-center justify-center gap-2">
        <Button variant="outline" disabled={busy} onClick={() => void handleCopyDebugInfo()}>
          {t("startupError.copyDebugInfo")}
        </Button>
        <Button variant="ghost" onClick={() => void handleRestart()}>
          {t("startupError.restartApp")}
        </Button>
      </div>
      {notice && (
        <p role="status" aria-live="polite" className="text-meta text-[var(--text-secondary)]">
          {notice}
        </p>
      )}
    </section>
  );
}
