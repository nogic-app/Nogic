import { useEffect, useRef, useState } from "react";
import {
  Download,
  FileSpreadsheet,
  FileText,
  FileType as FileTypeIcon,
  Presentation,
  RotateCcw,
} from "lucide-react";
import { requestSidecar } from "@/sidecarRequest.ts";
import {
  memoTemplateLabel,
  type MemoTemplateType,
} from "@/memoTemplates.ts";
import { useTranslation } from "react-i18next";

export type GeneratedFileType = "PDF" | "DOCX" | "XLSX" | "PPTX";
export type GeneratedFileStatus = "success" | "missing" | "error";

function isBoolean(value: unknown): value is boolean {
  return typeof value === "boolean";
}

interface GeneratedFileCardProps {
  fileName: string;
  fileType: GeneratedFileType;
  filePath: string;
  fileSize: number;
  templateType?: MemoTemplateType | null;
  status: GeneratedFileStatus;
  onRetry?: () => void | Promise<void>;
  onOpen: () => void | Promise<void>;
  onSaveAs: () => void | Promise<void>;
  errorMessage?: string;
}

function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "Unknown size";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function TypeIcon({ fileType }: { fileType: GeneratedFileType }) {
  if (fileType === "XLSX") return <FileSpreadsheet size={16} aria-hidden="true" />;
  if (fileType === "DOCX") return <FileTypeIcon size={16} aria-hidden="true" />;
  if (fileType === "PPTX") return <Presentation size={16} aria-hidden="true" />;
  return <FileText size={16} aria-hidden="true" />;
}

export function GeneratedFileCard({
  fileName,
  fileType,
  filePath,
  fileSize,
  templateType,
  status,
  onRetry,
  onOpen,
  onSaveAs,
  errorMessage,
}: GeneratedFileCardProps) {
  const { t } = useTranslation();
  const [actionError, setActionError] = useState<string | null>(null);
  const [currentStatus, setCurrentStatus] = useState(status);
  const [isRetrying, setIsRetrying] = useState(false);
  const retryingRef = useRef(false);

  useEffect(() => {
    setCurrentStatus(status);
    if (status !== "success" || !filePath) return;
    let active = true;
    void requestSidecar<boolean>(
      "check_file_exists",
      { file_path: filePath },
      isBoolean,
    )
      .then((exists) => {
        if (active) setCurrentStatus(exists ? "success" : "missing");
      })
      .catch((error: unknown) => {
        console.error("Could not verify a generated file.", error);
      });
    return () => {
      active = false;
    };
  }, [filePath, status]);

  async function runAction(action: () => void | Promise<void>) {
    setActionError(null);
    try {
      await action();
    } catch (error) {
      console.error("A generated-file action failed.", error);
      setActionError(error instanceof Error ? error.message : String(error));
    }
  }

  async function runRetry() {
    if (!onRetry || retryingRef.current) return;
    retryingRef.current = true;
    setIsRetrying(true);
    setActionError(null);
    try {
      await onRetry();
    } catch (error) {
      console.error("Could not retry the generated file.", error);
      setActionError(error instanceof Error ? error.message : String(error));
    } finally {
      retryingRef.current = false;
      setIsRetrying(false);
    }
  }

  if (currentStatus === "missing") {
    return (
      <section className="mt-3 rounded-lg border border-border bg-elevated p-4">
        <p className="text-sec italic text-secondary">{t("generatedFile.fileMovedOrDeleted")}</p>
        {onRetry && (
          <button
            type="button"
            disabled={isRetrying}
            aria-busy={isRetrying}
            className="mt-3 rounded-md border border-border px-3 py-1.5 text-sec text-primary transition-colors hover:bg-[var(--bg-muted)]"
            onClick={() => void runRetry()}
          >
            {isRetrying ? t("generatedFile.retrying") : t("generatedFile.createAgain")}
          </button>
        )}
      </section>
    );
  }

  if (currentStatus === "error") {
    return (
      <section className="mt-3 rounded-lg border border-border bg-elevated p-4">
        <p className="text-sec font-medium text-primary">{t("generatedFile.couldNotCreateFile")}</p>
        <p className="mt-1 text-meta text-secondary">
          {errorMessage || t("generatedFile.modelCouldNotFinish")}
        </p>
        {onRetry && (
          <button
            type="button"
            disabled={isRetrying}
            aria-busy={isRetrying}
            className="mt-3 rounded-md border border-border px-3 py-1.5 text-sec text-primary transition-colors hover:bg-[var(--bg-muted)] disabled:cursor-wait disabled:opacity-60"
            onClick={() => void runRetry()}
          >
            <RotateCcw className={`mr-1.5 inline ${isRetrying ? "animate-spin" : ""}`} size={14} aria-hidden="true" />
            {isRetrying ? t("generatedFile.retrying") : t("generatedFile.tryAgain")}
          </button>
        )}
        {actionError && (
          <p className="mt-2 text-meta text-[var(--danger)]">{actionError}</p>
        )}
      </section>
    );
  }

  return (
    <section
      title={filePath || undefined}
      className="mt-4 rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] p-4"
    >
      <div className="flex items-center justify-between gap-3">
        <div className="flex min-w-0 flex-1 items-center gap-3">
          <div
            title={`${fileType} · ${formatFileSize(fileSize)}`}
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg p-2 ${
              fileType === "PPTX"
                ? "bg-[var(--warning-bg)] text-[var(--warning)]"
                : "bg-[var(--bg-muted)] text-[var(--accent)]"
            }`}
          >
            <TypeIcon fileType={fileType} />
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sec font-semibold text-primary">
              {fileName}
            </p>
            <p className="mt-0.5 text-meta text-secondary">{t("generatedFile.generatedJustNow")}</p>
            {templateType && (
              <p className="mt-0.5 text-meta text-secondary">
                {t("generatedFile.template")}: {memoTemplateLabel(templateType)}
              </p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            className="rounded-md bg-[var(--fill)] px-3 py-1.5 text-sec font-medium text-white transition-opacity hover:opacity-90"
            onClick={() => void runAction(onOpen)}
          >
            {t("generatedFile.open")}
          </button>
          <button
            type="button"
            className="flex items-center gap-1.5 rounded-md border border-border px-3 py-1.5 text-sec text-primary transition-colors hover:bg-[var(--bg-muted)]"
            onClick={() => void runAction(onSaveAs)}
          >
            <Download size={14} aria-hidden="true" />
            {t("generatedFile.saveAs")}
          </button>
        </div>
      </div>
      {actionError && (
        <p className="mt-2 text-meta text-[var(--danger)]">{actionError}</p>
      )}
    </section>
  );
}
