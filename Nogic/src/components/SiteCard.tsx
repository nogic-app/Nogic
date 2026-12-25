import { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import html2canvas from "html2canvas";
import { useTranslation } from "react-i18next";
import "leaflet/dist/leaflet.css";
import markerIcon2x from "leaflet/dist/images/marker-icon-2x.png?url";
import markerIcon from "leaflet/dist/images/marker-icon.png?url";
import markerShadow from "leaflet/dist/images/marker-shadow.png?url";

const defaultIcon = L.icon({
  iconUrl: markerIcon,
  iconRetinaUrl: markerIcon2x,
  shadowUrl: markerShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  tooltipAnchor: [16, -28],
  shadowSize: [41, 41],
});

export interface SiteData {
  display_name: string;
  name?: string;
  subtitle?: string;
  type: string;
  lat: number;
  lon: number;
  area?: number | null;
  boundingbox?: string[] | null;
  geojson?: unknown;
  plants: string;
  water: string;
  notes: string;
  analysis?: SiteAnalysis;
}

export interface SiteAnalysis {
  walkability_score: number;
  street_density: number;
  intersection_count: number;
  nearby_amenities: Record<string, number>;
  attribution: string;
}

function formatArea(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value) || value <= 0) return "—";
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(2)} km²`;
  return `${Math.round(value).toLocaleString()} m²`;
}

function parseDisplayName(
  displayName: string,
  defaultSite: string,
): { title: string; subtitle: string } {
  const parts = displayName
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);
  if (parts.length <= 1) {
    return { title: displayName || defaultSite, subtitle: "OpenStreetMap" };
  }
  return {
    title: parts[0],
    subtitle: parts.slice(1).join(", "),
  };
}

export function SiteCard({ data }: { data: SiteData }) {
  const { t } = useTranslation();
  const mapElementRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const markerRef = useRef<L.Marker | null>(null);
  const geoJsonLayerRef = useRef<L.GeoJSON | null>(null);
  const [captureStatus, setCaptureStatus] = useState("");
  const parsed = useMemo(() => {
    if (data.name && data.subtitle) {
      return { title: data.name, subtitle: data.subtitle };
    }
    return parseDisplayName(data.display_name || t("site.defaultSite"), t("site.defaultSite"));
  }, [data, t]);

  const geoJson = data.geojson as GeoJSON.GeoJsonObject | undefined;

  useEffect(() => {
    const element = mapElementRef.current;
    if (!element) return;

    const map = L.map(element, { scrollWheelZoom: false }).setView(
      [data.lat, data.lon],
      15,
    );
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(map);
    const marker = L.marker([data.lat, data.lon], { icon: defaultIcon }).addTo(map);
    mapRef.current = map;
    markerRef.current = marker;

    const invalidateMapSize = () => map.invalidateSize();
    window.addEventListener("nogic-map-capture", invalidateMapSize);
    window.requestAnimationFrame(invalidateMapSize);

    return () => {
      window.removeEventListener("nogic-map-capture", invalidateMapSize);
      map.remove();
      if (mapRef.current === map) mapRef.current = null;
      if (markerRef.current === marker) markerRef.current = null;
      geoJsonLayerRef.current = null;
    };
  }, [data.lat, data.lon]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const center: L.LatLngExpression = [data.lat, data.lon];
    map.setView(center, 15);
    markerRef.current?.setLatLng(center);
    geoJsonLayerRef.current?.remove();
    geoJsonLayerRef.current = geoJson
      ? L.geoJSON(geoJson, {
          style: {
            color: "#4A6B4E",
            fillColor: "#DDE6D8",
            fillOpacity: 0.65,
            weight: 2,
          },
        }).addTo(map)
      : null;
  }, [data.lat, data.lon, geoJson]);

  async function captureMap() {
    const mapElement = mapRef.current?.getContainer();
    if (!mapElement) {
      setCaptureStatus(t("site.mapNotReady"));
      return;
    }

    setCaptureStatus("");
    mapRef.current?.invalidateSize();
    try {
      await new Promise<void>((resolve) =>
        window.requestAnimationFrame(() => resolve()),
      );
      const canvas = await html2canvas(mapElement, {
        useCORS: true,
        scale: 2,
        logging: false,
        backgroundColor: null,
      });
      const fileName =
        parsed.title
          .replace(/[^a-z0-9]+/gi, "-")
          .replace(/^-|-$/g, "")
          .toLowerCase() || "site";
      const link = document.createElement("a");
      link.download = `${fileName}-map.png`;
      link.href = canvas.toDataURL("image/png");
      link.click();
      setCaptureStatus(t("site.mapCaptured"));
    } catch (error) {
      console.error("Could not capture the site map.", error);
      setCaptureStatus(t("site.captureFailed"));
    }
  }

  return (
    <div className="relative isolate z-0 w-full max-w-[720px] overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-muted)]">
      <div
        ref={mapElementRef}
        className="leaflet-map-capture relative h-[220px] w-full overflow-hidden"
        style={{ height: 220, width: "100%" }}
      >
      </div>

      <div className="bg-[var(--bg-elevated)] p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="m-0 text-base font-semibold text-[var(--text-primary)]">
              {parsed.title}
            </h3>
            <p className="m-0 text-sec text-[var(--text-secondary)]">
              {parsed.subtitle}
            </p>
            <a
              href={`https://www.openstreetmap.org/?mlat=${data.lat}&mlon=${data.lon}#map=15/${data.lat}/${data.lon}`}
              target="_blank"
              rel="noreferrer"
              className="text-meta text-[var(--accent)] underline-offset-2 hover:underline"
            >
              {t("site.openInOpenStreetMap")}
            </a>
          </div>
          <button
            type="button"
            onClick={() => void captureMap()}
            className="shrink-0 rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-sec font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)]"
          >
            {t("site.captureMap")}
          </button>
        </div>
        <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="min-w-0">
            <dt className="text-meta text-[var(--text-secondary)]">{t("site.type")}</dt>
            <dd className="truncate text-sec text-[var(--text-primary)]">
              {data.type || t("site.defaultSite")}
            </dd>
          </div>
          <div className="min-w-0">
            <dt className="text-meta text-[var(--text-secondary)]">{t("site.area")}</dt>
            <dd className="truncate text-sec text-[var(--text-primary)]">
              {formatArea(data.area ?? null)}
            </dd>
          </div>
          <div className="min-w-0">
            <dt className="text-meta text-[var(--text-secondary)]">{t("site.plants")}</dt>
            <dd className="truncate text-sec text-[var(--text-primary)]" title={data.plants}>
              {data.plants || "—"}
            </dd>
          </div>
          <div className="min-w-0">
            <dt className="text-meta text-[var(--text-secondary)]">{t("site.water")}</dt>
            <dd className="truncate text-sec text-[var(--text-primary)]" title={data.water}>
              {data.water || "—"}
            </dd>
          </div>
        </dl>
        {captureStatus && (
          <p role="status" className="mt-2 text-meta text-[var(--text-secondary)]">
            {captureStatus}
          </p>
        )}
      </div>
      {data.analysis && (
        <section
          aria-label={t("site.intelligence")}
          className="border-t border-[var(--border)] bg-[var(--bg-elevated)] p-4"
        >
          <h4 className="m-0 text-sm font-semibold text-[var(--text-primary)]">
            {t("site.intelligence")}
          </h4>
          <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
            <div>
              <dt className="text-meta text-[var(--text-secondary)]">
                {t("site.walkability")}
              </dt>
              <dd className="text-sec text-[var(--text-primary)]">
                {data.analysis.walkability_score}/100
              </dd>
            </div>
            <div>
              <dt className="text-meta text-[var(--text-secondary)]">
                {t("site.streetDensity")}
              </dt>
              <dd className="text-sec text-[var(--text-primary)]">
                {data.analysis.street_density} km/km²
              </dd>
            </div>
            <div>
              <dt className="text-meta text-[var(--text-secondary)]">
                {t("site.intersections")}
              </dt>
              <dd className="text-sec text-[var(--text-primary)]">
                {data.analysis.intersection_count}
              </dd>
            </div>
          </dl>
          <p className="mt-3 text-meta text-[var(--text-secondary)]">
            {t("site.nearbyAmenities")}{" "}
            {Object.entries(data.analysis.nearby_amenities).length > 0
              ? Object.entries(data.analysis.nearby_amenities)
                  .map(([name, count]) => `${name} ×${count}`)
                  .join(" · ")
              : t("site.noAmenities")}
          </p>
          <p className="mt-2 text-meta text-[var(--text-secondary)]">
            {t("site.dataAttribution")}
          </p>
        </section>
      )}
    </div>
  );
}
