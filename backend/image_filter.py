"""Commons query and candidate filters for presentation images."""

from __future__ import annotations

import html
import re
import sys
from typing import Any

MIN_WIDTH = 800
MIN_HEIGHT = 600
ALLOWED_MIME = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
ALLOWED_LICENSES = {
    "cc0", "public domain", "cc by 2.0", "cc by 3.0", "cc by 4.0",
    "cc by-sa 2.0", "cc by-sa 3.0", "cc by-sa 4.0",
}
REJECT_CITIES = (
    "athens", "paris", "london", "berlin", "rome", "madrid", "barcelona",
    "tokyo", "new york", "venice", "florence", "vienna", "prague", "istanbul",
    "cairo", "mumbai", "beijing", "seoul", "sydney", "boston", "chicago",
    "toronto", "montreal", "mexico city", "sao paulo", "munich", "münchen",
    "múnich",
)
LOCATION_SEARCH_CONTEXT = {
    "casablanca": "morocco",
    "rabat": "morocco",
    "marrakech": "morocco",
    "fes": "morocco",
    "tangier": "morocco",
    "agadir": "morocco",
}
LOCATION_TITLE_ALIASES = {"casablanca": ("الدار البيضاء",)}
BANNED_TITLE_WORDS = (
    "map", "diagram", "chart", "logo", "icon", "sign", "screenshot", "book cover",
    "information board", "poster", "plaque", "billboard",
)
_BANNED_TITLE = re.compile(
    r"\b(?:" + "|".join(re.escape(word) for word in BANNED_TITLE_WORDS) + r")\b",
    re.IGNORECASE,
)
_TAG = re.compile(r"<[^>]+>")
_WHITESPACE = re.compile(r"\s+")
_SEARCH_STOP = {
    "a", "an", "the", "of", "for", "with", "and", "in", "on", "photo", "image",
}


def _search_terms(
    query: str,
    token: dict[str, Any],
    target_location: str | None = None,
) -> str:
    """Dedupe query + suffix into three terms (Commons search is AND-based)."""
    design = token.get("design", token) if isinstance(token, dict) else {}
    style = design.get("image_style") if isinstance(design, dict) else None
    suffix = str(style.get("search_suffix") or "") if isinstance(style, dict) else ""
    terms: list[str] = []
    for word in f"{query} {suffix}".split():
        word = re.sub(r"[^\w-]", "", word).casefold()
        if word and word not in _SEARCH_STOP and word not in terms:
            terms.append(word)
    location_terms = [
        re.sub(r"[^\w-]", "", word).casefold()
        for word in str(target_location or "").split()
    ]
    location_terms = [word for word in location_terms if word]
    context = LOCATION_SEARCH_CONTEXT.get(str(target_location or "").casefold())
    context_terms = [context] if context and context not in terms else []
    if location_terms:
        terms = [term for term in terms if term not in location_terms]
        terms = terms[
            : max(0, 3 - len(location_terms) - len(context_terms))
        ] + location_terms + context_terms
    return " ".join(terms[:3]) or query


def extract_target_location(user_query: str) -> str | None:
    """Detect a supported city or country in a presentation request."""
    cities = [
        "rabat", "casablanca", "marrakech", "fes", "tangier", "agadir",
        "paris", "london", "berlin", "barcelona", "madrid", "rome", "cairo",
        "tunis", "algiers", "dubai", "tokyo", "new york",
    ]
    query = str(user_query or "").casefold()
    for city in cities:
        if re.search(rf"(?<!\w){re.escape(city)}(?!\w)", query):
            return city.title()
    for country in ("morocco", "france", "spain"):
        if re.search(rf"(?<!\w){country}(?!\w)", query):
            return country.title()
    return None


def _mentions(text: str, term: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text))


def _is_explicit_target_match(title: str, target_location: str) -> bool:
    """Prefer a photo title that directly names the requested location."""
    target = target_location.casefold()
    title_lower = title.casefold()
    aliases = LOCATION_TITLE_ALIASES.get(target, ())
    if not target:
        return False
    if any(alias in title_lower for alias in aliases):
        return True
    if target not in title_lower:
        return False
    quoted_name = re.search(rf"""['"]\s*{re.escape(target)}\s*['"]""", title_lower)
    return quoted_name is None


def _is_rejected_location(title: str, target_location: str) -> bool:
    """Reject titles that explicitly name a different major city."""
    if not target_location:
        return False
    title_lower = title.casefold()
    target_lower = target_location.casefold()
    return any(
        city not in target_lower and _mentions(title_lower, city)
        for city in REJECT_CITIES
    )


def _plain(value: Any) -> str:
    """Strip Commons' HTML metadata down to one readable line."""
    text = _TAG.sub(" ", str(value or ""))
    return _WHITESPACE.sub(" ", html.unescape(text)).strip()


def _meta(info: dict[str, Any], key: str) -> str:
    metadata = info.get("extmetadata")
    value = metadata.get(key) if isinstance(metadata, dict) else None
    if isinstance(value, dict):
        value = value.get("value")
    return _plain(value)


def _license_ok(raw: str) -> bool:
    name = _plain(raw).casefold().replace("creative commons", "cc")
    return _WHITESPACE.sub(" ", name).strip() in ALLOWED_LICENSES


def _title_ok(title: str) -> bool:
    stem = re.sub(r"^File:", "", title.strip(), flags=re.IGNORECASE)
    stem = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", stem)
    return not _BANNED_TITLE.search(stem)


def _pages(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    query = payload.get("query")
    pages = query.get("pages") if isinstance(query, dict) else None
    if not isinstance(pages, dict):
        return []
    ordered = [page for page in pages.values() if isinstance(page, dict)]
    ordered.sort(key=lambda page: int(page.get("index") or 999))
    return ordered


def _filter_candidate(
    candidate: dict[str, Any],
    target_location: str | None,
    *,
    min_width: int = MIN_WIDTH,
    min_height: int = MIN_HEIGHT,
    check_location: bool = True,
) -> bool:
    title = str(candidate.get("title") or "")
    info_list = candidate.get("imageinfo")
    info = info_list[0] if isinstance(info_list, list) and info_list else {}
    if not isinstance(info, dict):
        info = {}
    mime = str(info.get("mime") or "")
    if mime.casefold() not in ALLOWED_MIME:
        print(
            f"[IMAGE-FILTER] ✗ {title} — bad mime: {mime}",
            file=sys.stderr,
            flush=True,
        )
        return False
    try:
        width = int(info.get("width") or 0)
        height = int(info.get("height") or 0)
    except (TypeError, ValueError):
        width, height = 0, 0
    if width < min_width or height < min_height:
        print(
            f"[IMAGE-FILTER] ✗ {title} — too small: {width}x{height}",
            file=sys.stderr,
            flush=True,
        )
        return False
    license_name = _meta(info, "LicenseShortName")
    if not _license_ok(license_name):
        print(
            f"[IMAGE-FILTER] ✗ {title} — bad license: {license_name}",
            file=sys.stderr,
            flush=True,
        )
        return False
    description = _meta(info, "ImageDescription")
    if not _title_ok(title) or _BANNED_TITLE.search(description):
        print(f"[IMAGE-FILTER] ✗ {title} — bad keyword", file=sys.stderr, flush=True)
        return False
    if check_location and target_location and _is_rejected_location(
        title, target_location
    ):
        print(
            f"[IMAGE-FILTER] ✗ {title} — rejected location",
            file=sys.stderr,
            flush=True,
        )
        return False
    print(
        f"[IMAGE-FILTER] ✓ {title} — {license_name}",
        file=sys.stderr,
        flush=True,
    )
    return True


def _select(
    payload: Any,
    target_location: str | None = None,
    relaxed: bool = False,
) -> tuple[dict[str, Any] | None, str]:
    pages = _pages(payload)
    if not pages:
        return None, "no results"
    preferred: list[dict[str, Any]] = []
    fallback: list[dict[str, Any]] = []
    for page in pages:
        if not _filter_candidate(
            page,
            target_location,
            min_width=600 if relaxed else MIN_WIDTH,
            min_height=400 if relaxed else MIN_HEIGHT,
            check_location=not relaxed,
        ):
            continue
        title = str(page.get("title") or "")
        if target_location and _is_explicit_target_match(title, target_location):
            preferred.append(page)
        else:
            fallback.append(page)
    candidates = preferred or fallback
    if candidates:
        return min(candidates, key=lambda page: int(page.get("index") or 999)), ""
    return None, "all results filtered out"
