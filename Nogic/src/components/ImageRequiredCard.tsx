import { useEffect, useState } from "react";
import { convertFileSrc } from "@tauri-apps/api/core";
import { open } from "@tauri-apps/plugin-dialog";
import { ImageOff } from "lucide-react";
import { useTranslation } from "react-i18next";
import { isRecord, requestSidecar } from "@/sidecarRequest.ts";

interface ImageRequiredCardProps {
  generationId: string;
  slideIndex: number;
  heading: string;
  description: string;
}

function isSuccessfulResponse(
  value: unknown,
): value is { success: true } {
  return isRecord(value) && value.success === true;
}

export function ImageRequiredCard({
  generationId,
  slideIndex,
  heading,
  description,
}: ImageRequiredCardProps) {
  const { t } = useTranslation();
  const [imagePath, setImagePath] = useState<string | null>(null);
  const [sourceUrl, setSourceUrl] = useState("");
  const [sent, setSent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [waitingLong, setWaitingLong] = useState(false);

  useEffect(() => {
    const timer = window.setTimeout(() => setWaitingLong(true), 60_000);
    return () => window.clearTimeout(timer);
  }, []);

  async function chooseImage() {
    setError(null);
    try {
      const selected = await open({
        multiple: false,
        filters: [{ name: "Images", extensions: ["jpg", "jpeg", "png", "webp"] }],
      });
      if (typeof selected === "string") setImagePath(selected);
    } catch (cause) {
      console.error("Could not open the image picker.", cause);
      setError(String(cause));
    }
  }

  async function respond(response: "attach" | "skip") {
    if (submitting || (response === "attach" && !imagePath)) return;
    setSubmitting(true);
    setError(null);
    try {
      await requestSidecar(
        "respond_pptx_image",
        {
          generation_id: generationId,
          response,
          ...(response === "attach"
            ? { image_path: imagePath, source_url: sourceUrl.trim() }
            : {}),
        },
        isSuccessfulResponse,
      );
      setSent(true);
    } catch (cause) {
      console.error("Could not send the PPTX image response.", cause);
      setError(cause instanceof Error ? cause.message : String(cause));
      setSubmitting(false);
    }
  }

  return (
    <section className="my-4 rounded-xl border border-[var(--warning)]/30 bg-[var(--bg-elevated)] p-4">
      <header className="flex items-start gap-2">
        <ImageOff className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warning)]" aria-hidden="true" />
        <div className="min-w-0">
          <h3 className="text-sm font-medium text-[var(--text-primary)]">
            {t("pptx.imageRequiredTitle", { n: slideIndex })}
          </h3>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            {t("pptx.imageRequiredSubtitle", { heading })}
          </p>
        </div>
      </header>

      <div className="mt-3 rounded-lg bg-[var(--bg-muted)] p-3">
        <p className="text-xs text-[var(--text-secondary)]">
          {t("pptx.imageRequiredWhatWeNeed")}
        </p>
        <p className="mt-1 font-medium text-[var(--text-primary)]">
          {description}
        </p>
      </div>

      {sent ? (
        <p className="mt-4 text-sm font-medium text-[var(--accent)]" role="status">
          {t("pptx.imageRequiredSent")}
        </p>
      ) : (
        <>
          <div className="mt-4">
            <button
              type="button"
              onClick={() => void chooseImage()}
              disabled={submitting}
              className="rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sm text-[var(--text-primary)] hover:bg-[var(--bg-muted)] disabled:opacity-60"
            >
              {t("pptx.imageRequiredAttach")}
            </button>
            {imagePath && (
              <div className="mt-3 flex items-center gap-3">
                <img
                  src={convertFileSrc(imagePath)}
                  alt=""
                  className="h-14 w-14 rounded-md border border-[var(--border)] object-cover"
                />
                <div className="min-w-0 flex-1">
                  <label className="sr-only" htmlFor={`image-source-${generationId}-${slideIndex}`}>
                    {t("pptx.imageRequiredSourceUrl")}
                  </label>
                  <input
                    id={`image-source-${generationId}-${slideIndex}`}
                    type="url"
                    value={sourceUrl}
                    onChange={(event) => setSourceUrl(event.target.value)}
                    placeholder={t("pptx.imageRequiredSourceUrl")}
                    className="w-full rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sm text-[var(--text-primary)]"
                  />
                  <p className="mt-1 text-xs text-[var(--text-secondary)]">
                    {t("pptx.imageRequiredSourceUrlHint")}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void respond("attach")}
                  disabled={submitting}
                  className="rounded-md bg-[var(--fill)] px-3 py-2 text-sm font-medium text-[var(--on-accent)] disabled:opacity-60"
                >
                  {t("pptx.imageRequiredUse")}
                </button>
              </div>
            )}
          </div>

          <div className="mt-4 border-t border-[var(--border)] pt-3">
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => void respond("skip")}
                disabled={submitting}
                className="rounded-md border border-[var(--border)] px-3 py-2 text-sm text-[var(--text-primary)] hover:bg-[var(--bg-muted)] disabled:opacity-60"
              >
                {t("pptx.imageRequiredSkip")}
              </button>
              <button
                type="button"
                onClick={() => void respond("skip")}
                disabled={submitting}
                className="rounded-md border border-[var(--border)] px-3 py-2 text-sm text-[var(--text-primary)] hover:bg-[var(--bg-muted)] disabled:opacity-60"
              >
                {t("pptx.imageRequiredSkipAction")}
              </button>
            </div>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              {t("pptx.imageRequiredSkipHint")}
            </p>
          </div>
          {waitingLong && (
            <p className="mt-3 text-xs text-[var(--text-secondary)]" role="status">
              {t("pptx.imageRequiredTimeout")}
            </p>
          )}
          {error && (
            <p className="mt-3 text-xs text-[var(--danger)]" role="alert">
              {error}
            </p>
          )}
        </>
      )}
    </section>
  );
}
