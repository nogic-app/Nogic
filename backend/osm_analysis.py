"""Opt-in OSMnx site analysis for `/analyze-site` (ADR-126).

Nothing leaves the machine unless External APIs is on in Settings →
Advanced *and* the user asks for a site analysis. The walk network comes
from OpenStreetMap through OSMnx, with the attribution on every answer.
"""

from __future__ import annotations

import math
import re
import sys
import time
from typing import Any

from site_search import search_location
from weather_api import external_apis_enabled

ATTRIBUTION = ("Street network data © OpenStreetMap contributors (ODbL 1.0), fetched live via OSMnx — not local data.")
DISABLED_NOTICE = (
    "Site analysis is off. Nogic keeps everything on your machine unless "
    "you allow it otherwise: turn on External APIs in Settings → Advanced."
)
USAGE_HINT = "Use /analyze-site <lat>, <lon> or /analyze-site <place> — for example, /analyze-site 34.0209, -6.8416."
NO_MATCH = "No match on OpenStreetMap for that location. Try adding the city."
NO_INTERNET = "No internet connection. The street network could not be fetched."
NO_DATA = "OpenStreetMap returned no walkable street network for that point."
BUSY = "OpenStreetMap's Overpass server is busy right now. Try again in a moment."
UNAVAILABLE = "The OSMnx analysis library is not installed in this build."
COORD_ERROR = "Coordinates must be written as latitude, longitude (±90 / ±180)."
_COORDINATES = re.compile(r"^\s*(-?\d{1,3}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*$")
_ATTEMPTS = 3  # the public Overpass endpoint returns transient 502/429s


def _log(message: str) -> None:
    print(f"[OSM] {message}", file=sys.stderr, flush=True)


def _load_osmnx() -> Any:
    """Import OSMnx lazily so sidecar startup never pays for it."""
    try:
        import osmnx as ox
    except ImportError:
        return None
    return ox


def _fetch_graph(ox: Any, point: tuple[float, float], dist: int) -> Any:
    """Download the walk network, retrying only transient failures."""
    error: Exception | None = None
    for attempt in range(_ATTEMPTS):
        try:
            return ox.graph_from_point(point, dist=dist, network_type="walk")
        except Exception as caught:  # noqa: BLE001 - OSMnx mixes transport and data errors
            error = caught
            transient = "ResponseStatusCodeError" in type(caught).__name__ or isinstance(caught, OSError)
            if not transient or attempt == _ATTEMPTS - 1:
                break
            _log(f"retrying after {type(caught).__name__} (attempt {attempt + 1})")
            time.sleep(2 ** attempt)
    return error


def _nearby_amenities(ox: Any, point: tuple[float, float], radius_m: int) -> dict[str, int]:
    """Count points of interest around the site; empty when Overpass says no."""
    try:
        pois = ox.features_from_point(
            point, tags={"amenity": True, "leisure": True, "shop": True}, dist=radius_m
        )
    except Exception as error:  # noqa: BLE001 - amenity lookup is best effort
        _log(f"amenity lookup skipped: {type(error).__name__}")
        return {}
    counts: dict[str, int] = {}
    for _, row in pois.iterrows():
        label = next((row.get(tag) for tag in ("amenity", "leisure", "shop")
                      if isinstance(row.get(tag), str) and row.get(tag)), None)
        if label:
            counts[label] = counts.get(label, 0) + 1
    return dict(sorted(counts.items(), key=lambda item: -item[1])[:8])


def analyze_site(lat: float, lon: float, radius_m: int = 500) -> dict[str, Any]:
    """Walkability metrics for one coordinate (ADR-126): street density in
    km per km², intersection count, average street length in metres, nearby
    amenities, and a documented 0-100 walkability score. Returns
    `{"error": ...}` instead of raising when anything is unavailable."""
    if not external_apis_enabled():
        return {"error": "disabled"}
    ox = _load_osmnx()
    if ox is None:
        return {"error": "unavailable"}
    ox.settings.use_cache = False  # never write a cache folder into the app dir
    ox.settings.requests_timeout = 60  # the public Overpass endpoint routinely needs 30-45s
    point = (round(lat, 5), round(lon, 5))
    graph = _fetch_graph(ox, point, max(100, int(radius_m)))
    if hasattr(graph, "edges"):
        return _metrics(graph, ox, point, radius_m)
    name = type(graph).__name__ if isinstance(graph, Exception) else "Unknown"
    _log(f"graph fetch failed: {name}: {graph}")
    if "ResponseStatusCodeError" in name or "Timeout" in name:
        return {"error": "busy"}
    return {"error": "no_internet" if isinstance(graph, OSError) else "no_data"}


def _metrics(graph: Any, ox: Any, point: tuple[float, float], radius_m: int) -> dict[str, Any]:
    """Deduplicate the directed edges and derive the walkability numbers."""
    area_km2 = math.pi * (radius_m / 1000) ** 2
    lengths: dict[tuple[int, int], float] = {}
    adjacency: dict[int, set[int]] = {}
    for source, target, data in graph.edges(data=True):
        start, end = sorted((int(source), int(target)))
        segment = (start, end)
        lengths[segment] = max(lengths.get(segment, 0.0), float(data.get("length") or 0.0))
        adjacency.setdefault(start, set()).add(end)
        adjacency.setdefault(end, set()).add(start)

    total_m = sum(lengths.values())
    segment_count = len(lengths)
    intersections = sum(1 for neighbours in adjacency.values() if len(neighbours) >= 3)
    street_density = round(total_m / 1000 / area_km2, 1)
    avg_street_length = round(total_m / segment_count, 1) if segment_count else 0.0
    # Transparent heuristic: 60% street density (12 km/km² = full marks) and
    # 40% junction density (60 intersections/km² = full marks), capped at 100.
    density_score = min(street_density / 12.0, 1.0)
    junction_score = min(intersections / area_km2 / 60.0, 1.0)
    walkability_score = round(100 * (0.6 * density_score + 0.4 * junction_score))
    _log(f"{point} density={street_density} intersections={intersections} score={walkability_score}")
    return {
        "street_density": street_density,
        "intersection_count": intersections,
        "walkability_score": walkability_score,
        "nearby_amenities": _nearby_amenities(ox, point, max(100, int(radius_m))),
        "avg_street_length": avg_street_length,
        "attribution": ATTRIBUTION,
    }


def format_analysis_answer(result: dict[str, Any], label: str) -> str:
    """Render one citable, attributed site-analysis block as Markdown."""
    amenities = result.get("nearby_amenities")
    nearby = (" · ".join(f"{name} ×{count}" for name, count in list(amenities.items())[:6])
              if isinstance(amenities, dict) and amenities
              else "None recorded within the radius.")
    return "\n".join([
        f"**Site analysis · {label}**",
        "",
        f"- Walkability score: {result.get('walkability_score', 0)}/100",
        f"- Street density: {result.get('street_density', 0)} km of street per km²",
        f"- Intersections: {result.get('intersection_count', 0)}",
        f"- Average street length: {result.get('avg_street_length', 0)} m",
        f"- Nearby amenities: {nearby}",
        "",
        str(result.get("attribution") or ATTRIBUTION),
    ])


def _answer(text: str, emit: Any, req_id: Any) -> dict[str, Any]:
    emit({"type": "chat_chunk", "id": req_id, "content": text})
    return {"answer": text, "sources": [], "plant_data": [], "site_data": None,
            "intent": "site_analysis", "web_used": False, "thinking": ""}


def run_analyze_site_command(argument: str, emit: Any, req_id: Any) -> dict[str, Any]:
    """Handle `/analyze-site <lat>, <lon>` or `/analyze-site <place>`."""
    target = " ".join((argument or "").split()).strip(" .?,;:\"'‘’“”")
    if not target:
        return _answer(USAGE_HINT, emit, req_id)
    if not external_apis_enabled():
        _log("blocked: External APIs setting is off")
        return _answer(DISABLED_NOTICE, emit, req_id)

    found = _COORDINATES.match(target)
    if found:
        lat, lon = float(found.group(1)), float(found.group(2))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return _answer(COORD_ERROR, emit, req_id)
        label = target
    else:
        emit({"type": "chat_step", "id": req_id, "step": "searching OpenStreetMap · reading the street network"})
        location = search_location(target)
        if location.get("error") == "no_internet":
            return _answer(NO_INTERNET, emit, req_id)
        if location.get("error"):
            return _answer(NO_MATCH, emit, req_id)
        lat, lon = float(location["lat"]), float(location["lon"])
        label = str(location.get("display_name") or target).split(",")[0].strip()

    emit({"type": "chat_step", "id": req_id, "step": "reading the OpenStreetMap street network"})
    result = analyze_site(lat, lon)
    error = result.get("error")
    messages = {"disabled": DISABLED_NOTICE, "unavailable": UNAVAILABLE,
                "no_internet": NO_INTERNET, "busy": BUSY}
    if error:
        return _answer(messages.get(str(error), NO_DATA), emit, req_id)
    return _answer(format_analysis_answer(result, label), emit, req_id)
