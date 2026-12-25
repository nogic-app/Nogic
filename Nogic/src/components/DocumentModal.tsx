import { useEffect, useState } from "react";
import { resolveResource } from "@tauri-apps/api/path";
import { readTextFile } from "@tauri-apps/plugin-fs";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { Markdown } from "./Markdown.tsx";

interface DocumentModalProps {
  filePath: string | null;
  titleKey: string;
  onClose: () => void;
}

export function DocumentModal({
  filePath,
  titleKey,
  onClose,
}: DocumentModalProps) {
  const { t } = useTranslation();
  const [content, setContent] = useState("");
  const [loading, setLoading] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);

  useEffect(() => {
    if (!filePath) return;

    let cancelled = false;
    setContent("");
    setLoading(true);
    setLoadFailed(false);

    const loadDocument = async () => {
      try {
        const path = await resolveResource(filePath);
        const document = await readTextFile(path);
        if (!cancelled) setContent(document);
      } catch (error) {
        console.error(`Could not load bundled document ${filePath}.`, error);
        if (!cancelled) setLoadFailed(true);
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    void loadDocument();
    return () => {
      cancelled = true;
    };
  }, [filePath]);

  useEffect(() => {
    if (!filePath) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.stopImmediatePropagation();
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown, true);
    return () => window.removeEventListener("keydown", handleKeyDown, true);
  }, [filePath, onClose]);

  if (!filePath) return null;

  return (
    <div
      className="fixed inset-0 z-[110] flex items-center justify-center bg-[var(--overlay)] p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label={t(titleKey)}
        className="flex h-[600px] w-[800px] max-h-[calc(100vh-32px)] max-w-[calc(100vw-32px)] flex-col overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] shadow-sm"
      >
        <header className="flex items-center justify-between border-b border-[var(--border)] px-6 py-4">
          <h2 className="text-title font-medium text-[var(--text-primary)]">
            {t(titleKey)}
          </h2>
          <button
            type="button"
            aria-label={t("settings.close")}
            title={t("settings.close")}
            onClick={onClose}
            className="sidebar-icon-button rounded-md p-1"
          >
            <X size={18} aria-hidden="true" />
          </button>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto px-6 py-5 text-sec leading-relaxed text-[var(--text-primary)]">
          {loading && (
            <p role="status" className="text-[var(--text-secondary)]">
              {t("settings.helpLoading")}
            </p>
          )}
          {loadFailed && (
            <p role="alert" className="text-[var(--text-secondary)]">
              {t("settings.helpLoadFailed")}
            </p>
          )}
          {!loading && !loadFailed && content && <Markdown>{content}</Markdown>}
        </div>
      </section>
    </div>
  );
}
