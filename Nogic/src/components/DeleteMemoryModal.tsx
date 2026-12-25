import { useState } from "react";
import { X } from "lucide-react";
import { message } from "@tauri-apps/plugin-dialog";
import { Button } from "./ui/button.tsx";
import { invoke } from "@tauri-apps/api/core";
import { listenSidecar as listen } from "@/sidecarEvents.ts";
import { useTranslation } from "react-i18next";

interface DeleteMemoryModalProps {
  open: boolean;
  onClose: () => void;
  onDeleted?: () => void;
}

type MemoryItem = "chatMemory" | "documents" | "images" | "otherFiles";

const ITEMS: ReadonlyArray<MemoryItem> = [
  "chatMemory",
  "documents",
  "images",
  "otherFiles",
];

type CheckedState = {
  [key in MemoryItem]: boolean;
};

export function DeleteMemoryModal({ open, onClose, onDeleted }: DeleteMemoryModalProps) {
  const { t } = useTranslation();
  const [checked, setChecked] = useState<CheckedState>({
    chatMemory: false,
    documents: false,
    images: false,
    otherFiles: false,
  });
  const [isDeleting, setIsDeleting] = useState(false);

  if (!open) return null;

  const handleDelete = async () => {
    const categories = ITEMS.flatMap((item) => {
      if (!checked[item]) return [];
      return item === "chatMemory" ? ["chats"] : ["files"];
    });
    if (categories.length === 0) return;
    setIsDeleting(true);
    const requestId = `delete_memory:${crypto.randomUUID()}`;
    try {
      await new Promise<void>(async (resolve, reject) => {
        const stop = await listen<string>("python-message", (event) => {
          let payload: { id?: unknown; type?: unknown; error?: unknown };
          try {
            payload = JSON.parse(event.payload) as typeof payload;
          } catch {
            return;
          }
          if (payload.id !== requestId) return;
          stop();
          if (payload.type === "response") resolve();
          else reject(
            new Error(
              typeof payload.error === "string"
                ? payload.error
                : t("errors.unknownSidecar"),
            ),
          );
        });
        await invoke("send_to_sidecar", {
          message: JSON.stringify({ action: "delete_memory", id: requestId, categories }),
        });
      });
      onDeleted?.();
      onClose();
    } catch (error) {
      console.error("Failed to delete selected memory.", error);
      await message(t("errors.deleteMemory", { error: String(error) }), {
        title: "Error",
        kind: "error",
      });
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-[110] flex items-center justify-center bg-black/50 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="flex w-full max-w-md flex-col rounded-xl bg-[var(--bg-elevated)] shadow-xl border border-[var(--border)]">
        <div className="flex items-center justify-between border-b border-[var(--border)] px-6 py-4">
          <h2 className="text-title font-medium text-[var(--text-primary)]">
            {t("memory.deleteTitle")}
          </h2>
          <button
            type="button"
            aria-label={t("common.closeDeleteMemory")}
            onClick={onClose}
            className="sidebar-icon-button rounded-md p-1"
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        <div className="px-6 py-4">
          <p className="text-sec text-[var(--text-secondary)]">
            {t("memory.deletePrompt")}
          </p>
          <div className="mt-4 space-y-3">
            {ITEMS.map((label) => (
              <label key={label} className="flex items-center gap-3 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={checked[label]}
                  onChange={() =>
                    setChecked((current) => ({
                      ...current,
                      [label]: !current[label],
                    }))
                  }
                  className="rounded border-[var(--border)] text-[var(--accent)] focus:ring-[var(--focus)]"
                />
                <span className="text-body text-[var(--text-primary)]">{t(`memory.categories.${label}`)}</span>
              </label>
            ))}
          </div>
        </div>
        <div className="border-t border-[var(--border)] px-6 py-3 flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button
            type="button"
            variant="accent"
            onClick={() => void handleDelete()}
            disabled={isDeleting || !ITEMS.some((item) => checked[item])}
            className="bg-[var(--danger)] border-[var(--danger)] text-white hover:opacity-90"
          >
            {isDeleting ? t("memory.deleting") : t("memory.deleteSelected")}
          </Button>
        </div>
      </div>
    </div>
  );
}