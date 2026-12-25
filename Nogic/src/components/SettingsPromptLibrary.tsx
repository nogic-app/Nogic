import { useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { requestSidecar } from "@/sidecarRequest.ts";

interface SavedPrompt {
  id: string;
  title: string;
  content: string;
  created_at: string;
  auto_saved: boolean;
}

function isSavedPrompts(value: unknown): value is SavedPrompt[] {
  return (
    Array.isArray(value) &&
    value.every(
      (item) =>
        typeof item === "object" &&
        item !== null &&
        "id" in item &&
        typeof item.id === "string" &&
        "title" in item &&
        typeof item.title === "string" &&
        "content" in item &&
        typeof item.content === "string" &&
        "created_at" in item &&
        typeof item.created_at === "string" &&
        "auto_saved" in item &&
        typeof item.auto_saved === "boolean",
    )
  );
}

function isSuccess(value: unknown): value is { success: true } {
  return (
    typeof value === "object" &&
    value !== null &&
    "success" in value &&
    value.success === true
  );
}

function savedDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString();
}

export function SettingsPromptLibrary() {
  const { t } = useTranslation();
  const [prompts, setPrompts] = useState<SavedPrompt[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyPromptId, setBusyPromptId] = useState<string | null>(null);
  const [deleteAllOpen, setDeleteAllOpen] = useState(false);
  const [deletingAll, setDeletingAll] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void requestSidecar<SavedPrompt[]>("get_prompts", {}, isSavedPrompts)
      .then((result) => {
        if (active) setPrompts(result);
      })
      .catch((loadError: unknown) => {
        console.error("Could not load the saved prompts.", loadError);
        if (active) setError(String(loadError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const deletePrompt = async (promptId: string) => {
    setError(null);
    setBusyPromptId(promptId);
    try {
      await requestSidecar(
        "delete_prompt",
        { prompt_id: promptId },
        isSuccess,
      );
      setPrompts((current) =>
        current.filter((prompt) => prompt.id !== promptId),
      );
    } catch (deleteError) {
      console.error("Could not delete the saved prompt.", deleteError);
      setError(String(deleteError));
    } finally {
      setBusyPromptId(null);
    }
  };

  const deleteAllPrompts = async () => {
    setError(null);
    setDeletingAll(true);
    try {
      await requestSidecar("delete_all_prompts", {}, isSuccess);
      setPrompts([]);
      setDeleteAllOpen(false);
    } catch (deleteError) {
      console.error("Could not delete all saved prompts.", deleteError);
      setError(String(deleteError));
    } finally {
      setDeletingAll(false);
    }
  };

  return (
    <section className="mt-6">
      <header className="mb-2 flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold text-[var(--text-primary)]">
          {t("promptLibrary.savedPrompts", { count: prompts.length })}
        </h3>
        <button
          type="button"
          disabled={prompts.length === 0 || loading || deletingAll}
          onClick={() => setDeleteAllOpen(true)}
          className="text-meta text-[var(--text-secondary)] underline-offset-2 hover:text-[var(--text-primary)] hover:underline disabled:cursor-not-allowed disabled:opacity-40"
        >
          {t("promptLibrary.deleteAll")}
        </button>
      </header>
      <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] px-4">
        {loading ? (
          <p className="py-4 text-meta text-[var(--text-secondary)]">
            {t("promptLibrary.loading")}
          </p>
        ) : prompts.length === 0 ? (
          <p className="py-4 text-meta text-[var(--text-secondary)]">
            {t("promptLibrary.noSavedPrompts")}
          </p>
        ) : (
          <ul className="divide-y divide-[var(--border)]">
            {prompts.map((prompt) => (
              <li
                key={prompt.id}
                className="flex items-start justify-between gap-3 py-3"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="truncate text-sec font-medium text-[var(--text-primary)]">
                      {prompt.title}
                    </p>
                    {prompt.auto_saved ? (
                      <span className="rounded-full border border-[var(--border)] bg-[var(--bg-muted)] px-1.5 py-0.5 text-[10px] text-[var(--text-secondary)]">
                        {t("promptLibrary.autoSaved")}
                      </span>
                    ) : null}
                  </div>
                  <p className="mt-1 text-meta text-[var(--text-secondary)]">
                    {prompt.content.slice(0, 60)}
                    {prompt.content.length > 60 ? "…" : ""}
                  </p>
                  <p className="mt-1 text-meta text-[var(--text-tertiary)]">
                    {t("promptLibrary.savedDate", {
                      date: savedDate(prompt.created_at),
                    })}
                  </p>
                </div>
                <button
                  type="button"
                  aria-label={t("promptLibrary.deletePrompt", {
                    title: prompt.title,
                  })}
                  disabled={busyPromptId !== null || deletingAll}
                  onClick={() => void deletePrompt(prompt.id)}
                  className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-[var(--text-tertiary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)] disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <Trash2 size={15} aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      {error ? (
        <p role="alert" className="mt-2 text-meta text-[var(--danger)]">
          {error}
        </p>
      ) : null}
      {deleteAllOpen ? (
        <div className="fixed inset-0 z-[110] flex items-center justify-center bg-[var(--overlay)] p-4">
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-all-prompts-title"
            className="w-full max-w-md rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] p-5 shadow-quiet"
          >
            <h4
              id="delete-all-prompts-title"
              className="text-title font-semibold text-[var(--text-primary)]"
            >
              {t("promptLibrary.confirmDeleteAll")}
            </h4>
            <p className="mt-2 text-sec text-[var(--text-secondary)]">
              {t("promptLibrary.confirmDeleteAllDescription")}
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                disabled={deletingAll}
                onClick={() => setDeleteAllOpen(false)}
                className="rounded-md border border-[var(--border)] px-3 py-2 text-sec text-[var(--text-primary)] hover:bg-[var(--bg-muted)] disabled:opacity-40"
              >
                {t("chat.cancel")}
              </button>
              <button
                type="button"
                disabled={deletingAll}
                onClick={() => void deleteAllPrompts()}
                className="rounded-md bg-[var(--danger)] px-3 py-2 text-sec font-medium text-white hover:opacity-90 disabled:opacity-40"
              >
                {t("promptLibrary.deleteAll")}
              </button>
            </div>
          </section>
        </div>
      ) : null}
    </section>
  );
}
