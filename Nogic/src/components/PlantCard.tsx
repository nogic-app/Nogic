import { useState, type ReactNode } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Pill } from "./Pill.tsx";

/** Latin binomials stay LTR in JetBrains Mono, isolated so they never break RTL flow. */
export function Latin({ children }: { children: ReactNode }) {
  return (
    <span dir="ltr" className="font-mono" style={{ unicodeBidi: "isolate" }}>
      {children}
    </span>
  );
}

export interface Plant {
  id: string;
  latin: string;
  common: string;
  water: string;
  sun: string;
  nativeRegion: string;
  sourceUrl: string;
  /** Verbatim quote. Never invent: use the TODO placeholder until sourced. */
  quote: string;
  verified: boolean;
  verification: PlantVerification;
}

export type PlantVerification = "verified" | "gbif" | "unverified";

export interface PlantLabels {
  verified: string;
  gbif: string;
  unverified: string;
  water: string;
  sun: string;
  source: string;
}

/**
 * Bulk-imported rows may carry several ` | `-joined provenance URLs.
 * The first one is the canonical source for the card and its link.
 */
export function primarySourceUrl(url: string): string {
  return url.split("|")[0]?.trim() ?? "";
}

/** Map a provenance URL to the name of the body that published it. */
export function sourceLabel(url: string): string {
  const primaryUrl = primarySourceUrl(url);
  let hostname: string;
  try {
    hostname = new URL(primaryUrl).hostname.toLowerCase();
  } catch {
    return primaryUrl;
  }
  if (hostname.endsWith("kew.org")) return "Kew POWO";
  if (hostname.endsWith("rhs.org.uk")) return "RHS";
  if (hostname.endsWith("ncsu.edu")) return "NC State Extension";
  return hostname.replace(/^www\./, "");
}

interface PlantCardProps {
  plant: Plant;
  labels?: PlantLabels;
  defaultOpen?: boolean;
  selected?: boolean;
  onSelectionChange?: (selected: boolean) => void;
}

export function PlantCard({
  plant,
  labels,
  defaultOpen = false,
  selected = false,
  onSelectionChange,
}: PlantCardProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(defaultOpen);

  // Imported rows may leave trait or name fields blank. Treat whitespace as
  // absent so the card hides the row instead of rendering a dangling label.
  const latin = plant.latin.trim();
  const common = plant.common.trim();
  const water = plant.water.trim();
  const sun = plant.sun.trim();
  const quote = plant.quote.trim();
  const sourceUrl = primarySourceUrl(plant.sourceUrl);
  const cardLabels: PlantLabels = labels ?? {
    verified: t("plants.verified"),
    gbif: t("plants.verifiedByGbif"),
    unverified: t("plants.unverified"),
    water: t("plants.water"),
    sun: t("plants.sun"),
    source: t("plants.source"),
  };
  const verificationLabel = cardLabels[plant.verification];
  const verificationVariant =
    plant.verification === "verified"
      ? "accent"
      : plant.verification === "gbif"
        ? "gbif"
        : "warning";

  return (
    <li>
      <div
        className={`overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] ${
          selected ? "ring-1 ring-[var(--accent)]" : ""
        }`}
      >
        <div className="flex items-center justify-between p-3 hover:bg-[var(--bg-muted)]/50">
          <div className="flex min-w-0 flex-1 items-center gap-2">
            {onSelectionChange && (
              <input
                type="checkbox"
                checked={selected}
                aria-label={t("plants.selectForComparison", {
                  name: common || latin,
                })}
                onChange={(event) => onSelectionChange(event.target.checked)}
                onClick={(event) => event.stopPropagation()}
                className="accent-[var(--accent)]"
              />
            )}
            <button
              type="button"
              aria-expanded={open}
              onClick={() => setOpen((current) => !current)}
              className="flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1 text-start text-sm"
            >
              <Latin>{latin}</Latin>
              {common && <span className="text-secondary">{common}</span>}
              <Pill variant={verificationVariant}>{verificationLabel}</Pill>
              {water && (
                <span className="text-secondary">
                  {cardLabels.water}: {water}
                </span>
              )}
            </button>
          </div>
          <button
            type="button"
            aria-label={t(
              open ? "plants.collapseDetails" : "plants.expandDetails",
            )}
            aria-expanded={open}
            onClick={() => setOpen((current) => !current)}
            className="ml-2 shrink-0 rounded-md p-1 text-secondary hover:bg-[var(--bg-muted)]"
          >
            {open ? (
              <ChevronUp size={16} aria-hidden="true" />
            ) : (
              <ChevronDown size={16} aria-hidden="true" />
            )}
          </button>
        </div>

        {open && (
          <div className="border-t border-[var(--border)] p-4 text-sm text-secondary">
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
              {water && (
                <>
                  <dt>{cardLabels.water}</dt>
                  <dd>{water}</dd>
                </>
              )}
              {sun && (
                <>
                  <dt>{cardLabels.sun}</dt>
                  <dd>{sun}</dd>
                </>
              )}
              {sourceUrl && (
                <>
                  <dt>{cardLabels.source}</dt>
                  <dd className="min-w-0">
                    {sourceLabel(sourceUrl)}{" "}
                    <a
                      href={sourceUrl}
                      target="_blank"
                      rel="noreferrer"
                      dir="ltr"
                      className="inline-block max-w-full break-all rounded-md font-mono text-meta text-[var(--accent)] hover:underline"
                      style={{ unicodeBidi: "isolate" }}
                    >
                      {sourceUrl}
                    </a>
                  </dd>
                </>
              )}
            </dl>
            {quote && (
              <blockquote className="mt-3 border-s-2 border-[var(--border-strong)] ps-3 italic text-secondary">
                <span dir="ltr" style={{ unicodeBidi: "isolate" }}>
                  {quote}
                </span>
              </blockquote>
            )}
          </div>
        )}
      </div>
    </li>
  );
}
