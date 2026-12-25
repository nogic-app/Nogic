import { useEffect, useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  FileText,
  Minus,
  Plus,
  X,
} from "lucide-react";
import { convertFileSrc } from "@tauri-apps/api/core";
import { Document, Page, pdfjs } from "react-pdf";
import type { TFunction } from "i18next";
import "react-pdf/dist/Page/AnnotationLayer.css";
import "react-pdf/dist/Page/TextLayer.css";

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

export interface PdfViewerPanelProps {
  filePath: string;
  initialPage: number;
  country: string;
  citationIndex: number;
  citationCount: number;
  onClose: () => void;
  t: TFunction;
}

export function PdfViewerPanel({
  filePath,
  initialPage,
  country,
  citationIndex,
  citationCount,
  onClose,
  t,
}: PdfViewerPanelProps) {
  const [page, setPage] = useState(Math.max(1, initialPage));
  const [pageCount, setPageCount] = useState<number | null>(null);
  const [scale, setScale] = useState(1.0);
  const [containerWidth, setContainerWidth] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const pdfUrl =
    filePath.startsWith("http") || filePath.startsWith("asset:")
      ? filePath
      : convertFileSrc(filePath);
  const filename = filePath.split(/[\\/]/).pop() || filePath;

  useEffect(() => {
    setPage(Math.max(1, initialPage));
    setPageCount(null);
    setScale(1.0);
    setError(null);
  }, [filePath, initialPage]);

  useEffect(() => {
    const container = scrollContainerRef.current;
    if (!container) return;

    const measureWidth = () => {
      setContainerWidth(Math.max(1, container.clientWidth - 32));
    };
    measureWidth();
    const observer = new ResizeObserver(measureWidth);
    observer.observe(container);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const container = scrollContainerRef.current;
    if (!container) return;

    const handleWheel = (event: WheelEvent) => {
      if (!event.ctrlKey) return;
      event.preventDefault();
      const direction = event.deltaY < 0 ? 1 : -1;
      setScale((current) =>
        Math.min(1.6, Math.max(0.6, Math.round((current + direction * 0.1) * 10) / 10)),
      );
    };
    container.addEventListener("wheel", handleWheel, { passive: false });
    return () => container.removeEventListener("wheel", handleWheel);
  }, []);

  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [onClose]);

  // In-flow side panel, not a fixed overlay: isolation plus a low stacking
  // level keeps it above the conversation without competing with modals.
  return (
    <section
      aria-label={t("pdfViewer.label", { name: filename })}
      className="relative isolate z-10 flex flex-col h-full w-full min-h-0 overflow-hidden bg-[var(--bg-muted)] text-[var(--text-primary)]"
    >
      <header className="flex shrink-0 items-center gap-2 border-b border-[var(--border)] bg-[var(--bg-side)] p-3">
        <FileText
          size={16}
          aria-hidden="true"
          className="shrink-0 text-[var(--accent)]"
        />
        <p
          className="min-w-0 flex-1 truncate text-sm font-medium"
          title={filename}
        >
          {filename}
        </p>
        <span className="shrink-0 rounded-full bg-[var(--bg-muted)] px-2 py-1 text-[11px] text-[var(--text-secondary)]">
          {country.toUpperCase()}
        </span>
        <div className="flex shrink-0 items-center gap-1 border-r border-[var(--border)] px-1.5">
          <button
            type="button"
            aria-label={t("pdf.previousPage")}
            title={t("pdf.previousPage")}
            disabled={page <= 1}
            onClick={() => setPage((current) => Math.max(1, current - 1))}
            className="rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] disabled:opacity-40"
          >
            <ChevronLeft size={15} aria-hidden="true" />
          </button>
          <span
            className="min-w-12 text-center font-mono text-[11px] text-[var(--text-secondary)]"
            aria-live="polite"
          >
            {page} / {pageCount ?? "—"}
          </span>
          <button
            type="button"
            aria-label={t("pdf.nextPage")}
            title={t("pdf.nextPage")}
            disabled={pageCount === null || page >= pageCount}
            onClick={() =>
              setPage((current) =>
                pageCount === null
                  ? current
                  : Math.min(pageCount, current + 1),
              )
            }
            className="rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] disabled:opacity-40"
          >
            <ChevronRight size={15} aria-hidden="true" />
          </button>
        </div>
        <div className="flex shrink-0 items-center gap-1 border-r border-[var(--border)] px-1.5">
          <button
            type="button"
            aria-label={t("pdf.zoomOut")}
            title={t("pdf.zoomOut")}
            disabled={scale <= 0.6}
            onClick={() =>
              setScale((current) => Math.max(0.6, Math.round((current - 0.1) * 10) / 10))
            }
            className="rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] disabled:opacity-40"
          >
            <Minus size={14} aria-hidden="true" />
          </button>
          <span className="min-w-9 text-center font-mono text-[11px] text-[var(--text-secondary)]">
            {Math.round(scale * 100)}%
          </span>
          <button
            type="button"
            aria-label={t("pdf.zoomIn")}
            title={t("pdf.zoomIn")}
            disabled={scale >= 1.6}
            onClick={() =>
              setScale((current) => Math.min(1.6, Math.round((current + 0.1) * 10) / 10))
            }
            className="rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] disabled:opacity-40"
          >
            <Plus size={14} aria-hidden="true" />
          </button>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label={t("pdfViewer.close")}
          className="shrink-0 rounded-md p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
        >
          <X size={16} aria-hidden="true" />
        </button>
      </header>

      <div
        ref={scrollContainerRef}
        className="relative flex-1 min-h-0 overflow-auto bg-[var(--bg-muted)] p-4 flex flex-col items-center"
      >
        {error ? (
          <p role="alert" className="mt-8 text-sm text-[var(--danger)]">
            {error}
          </p>
        ) : (
          <Document
            file={pdfUrl}
            onLoadSuccess={({ numPages }) => {
              setPageCount(numPages);
              setPage(Math.min(Math.max(1, initialPage), numPages));
            }}
            onLoadError={(cause) => {
              console.error("PDF Load Error:", cause);
              setError(t("pdfViewer.loadError"));
            }}
            loading={
              <p className="mt-8 text-sm text-[var(--text-secondary)]">
                {t("pdfViewer.loading")}
              </p>
            }
            error={
              <p className="mt-8 text-sm text-[var(--danger)]">
                {t("pdfViewer.loadError")}
              </p>
            }
          >
            <div className="relative h-fit w-fit bg-white shadow-lg">
              <Page
                pageNumber={page}
                width={containerWidth}
                scale={scale}
                renderAnnotationLayer={false}
                renderTextLayer={false}
              />
              <div
                aria-hidden="true"
                className="pointer-events-none absolute left-[7%] top-[35%] h-[15%] w-[86%] rounded-sm border-l-[3px] border-[#4A6B4E] bg-[#DDE6D8]/80"
              />
            </div>
          </Document>
        )}
      </div>
      <footer className="flex shrink-0 flex-col items-center gap-1 border-t border-[var(--border)] bg-[var(--bg-side)] px-4 py-2">
        <div className="flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--bg-elevated)] px-4 py-2 text-sm">
          <FileText
            size={14}
            aria-hidden="true"
            className="text-[var(--accent)]"
          />
          {t("pdfViewer.citedPassageOf", {
            current: citationIndex,
            total: citationCount,
          })}
        </div>
        <p className="text-[10px] text-[var(--text-tertiary)] text-center w-full max-w-md mx-auto mt-2">
          {t("disclaimer.lawAccuracy")}
        </p>
      </footer>
    </section>
  );
}
