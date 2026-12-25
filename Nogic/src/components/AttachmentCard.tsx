import { convertFileSrc } from "@tauri-apps/api/core";
import {
  File as FileIcon,
  FileSpreadsheet,
  FileText,
  Leaf,
  Music,
  X,
} from "lucide-react";
import { MAX_FILE_SIZE, type FileAttachment } from "./FilePill.tsx";

interface AttachmentCardProps {
  file: FileAttachment;
  compact?: boolean;
  onRemove?: () => void;
}

const IMAGE_TYPES = new Set(["png", "jpg", "jpeg", "gif", "webp", "bmp"]);
const AUDIO_TYPES = new Set(["mp3", "wav", "m4a", "ogg"]);

function extensionOf(file: FileAttachment): string {
  const typedExtension = file.type.toLowerCase().replace(/^\./, "");
  if (typedExtension.includes("/")) {
    return file.name.split(".").pop()?.toLowerCase() ?? "";
  }
  return typedExtension || file.name.split(".").pop()?.toLowerCase() || "";
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function LeafOverlay() {
  return (
    <div className="absolute -bottom-1 -right-1 rounded-full border border-[var(--border)] bg-[var(--bg-elevated)] p-0.5">
      <Leaf className="h-2.5 w-2.5 text-[var(--accent)]" aria-hidden="true" />
    </div>
  );
}

function DocumentIcon({
  extension,
  compact,
}: {
  extension: string;
  compact: boolean;
}) {
  let Icon = FileIcon;
  let colorClasses =
    "bg-[var(--bg-muted)] text-[var(--text-secondary)]";

  if (AUDIO_TYPES.has(extension)) {
    Icon = Music;
    colorClasses = "bg-purple-500/10 text-purple-500";
  } else if (extension === "pdf") {
    Icon = FileText;
    colorClasses = "bg-red-500/10 text-red-500";
  } else if (["doc", "docx"].includes(extension)) {
    Icon = FileText;
    colorClasses = "bg-blue-500/10 text-blue-500";
  } else if (["xls", "xlsx"].includes(extension)) {
    Icon = FileSpreadsheet;
    colorClasses = "bg-green-500/10 text-green-500";
  }

  return (
    <div className={`relative shrink-0 ${compact ? "h-6 w-6" : "h-10 w-10"}`}>
      <div
        className={`flex h-full w-full items-center justify-center ${
          compact ? "rounded" : "rounded-md"
        } ${colorClasses}`}
      >
        <Icon
          className={compact ? "h-4 w-4" : "h-5 w-5"}
          aria-hidden="true"
        />
      </div>
      <LeafOverlay />
    </div>
  );
}

export function AttachmentCard({
  file,
  compact = false,
  onRemove,
}: AttachmentCardProps) {
  const extension = extensionOf(file);
  const isImage =
    file.type.toLowerCase().startsWith("image/") ||
    IMAGE_TYPES.has(extension);
  const tooLarge = file.size > MAX_FILE_SIZE;

  return (
    <div
      className={`flex min-w-0 items-center ${
        compact
          ? `w-fit max-w-[200px] gap-2 rounded-lg border p-1 pr-2 ${
              tooLarge
                ? "border-[var(--danger)] bg-[var(--danger)]/10"
                : "border-[var(--border)] bg-[var(--bg-elevated)]"
            }`
          : "gap-3 rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2"
      }`}
    >
      {isImage ? (
        compact ? (
          <div className="relative h-6 w-6 shrink-0">
            <img
              src={convertFileSrc(file.path)}
              alt=""
              className="h-6 w-6 rounded object-cover"
            />
            <LeafOverlay />
          </div>
        ) : (
          <img
            src={convertFileSrc(file.path)}
            alt=""
            className="h-10 w-10 shrink-0 rounded-md border border-[var(--border)] object-cover"
          />
        )
      ) : (
        <DocumentIcon extension={extension} compact={compact} />
      )}
      <div className="min-w-0 flex-1">
        <p
          className={`truncate ${
            compact
              ? `text-xs ${
                  tooLarge
                    ? "text-[var(--danger)]"
                    : "text-[var(--text-primary)]"
                }`
              : "text-sec font-medium"
          }`}
          title={file.name}
        >
          {file.name}
        </p>
        <p
          className={`text-meta ${
            compact && tooLarge ? "text-[var(--danger)]" : "text-secondary"
          }`}
        >
          {compact && tooLarge ? "Too Large · " : ""}
          {formatSize(file.size)}
        </p>
      </div>
      {compact && onRemove && (
        <button
          type="button"
          aria-label={`Remove ${file.name}`}
          onClick={onRemove}
          className="flex h-5 w-5 shrink-0 items-center justify-center rounded text-tertiary hover:bg-[var(--bg-muted)] hover:text-primary"
        >
          <X className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
