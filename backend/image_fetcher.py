"""Fetch freely licensed photos from Wikimedia Commons for presentations.

This is the first tier of the deck image chain (ADR-145): a real, attributed
Commons photo, then a locally generated Pillow visual, then the existing
text-only collapse. Only CC0, public-domain, and CC BY/CC BY-SA 2.0-4.0
bitmaps are accepted; every cached file keeps the metadata needed for the
credits slide.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import shutil
import sys
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import httpx

from image_filter import (
    ALLOWED_MIME,
    _filter_candidate,
    _meta,
    _pages,
    _plain,
    _search_terms,
    _select,
    extract_target_location,
)

__all__ = [
    "extract_target_location",
    "fetch_attribution_from_url",
    "fetch_wikimedia_image",
    "format_image_credit",
    "validate_image_relevance",
]

API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "Nogic/1.3 (https://github.com/nogic-app/nogic; contact@nogic.app)"
SEARCH_TIMEOUT = 8
DOWNLOAD_TIMEOUT = 10
MAX_BYTES = 15 * 1024 * 1024


def has_internet() -> bool:
    """Reuse the chat pipeline's cached 500 ms connectivity probe.

    ``NOGIC_FORCE_OFFLINE=1`` forces the offline branch for testing.
    """
    forced = os.getenv("NOGIC_FORCE_OFFLINE", "").strip().casefold()
    if forced in {"1", "true", "yes"}:
        return False
    from chat_stream import has_internet as check

    return check()


def format_image_credit(attribution: dict[str, Any]) -> str:
    title = str(attribution.get("title") or "Untitled").strip()
    author = str(attribution.get("author") or "Unknown author").strip()
    license_name = str(attribution.get("license") or "Free license").strip()
    source = str(attribution.get("source_name") or "Wikimedia Commons").strip()
    return f'"{title}" by {author} ({license_name}) — {source}'


def extract_short_credit(artist_raw: str) -> str:
    """Extract just the person or organization name from a verbose artist bio."""
    boilerplate = [
        r'^This Photo was taken by\s+',
        r'^Photo (?:by|taken by|courtesy of)\s+',
        r'^Copyright\s+(?:\(c\)|©)?\s*\d{4}\s+',
        r'^©\s*\d{4}\s+',
    ]
    cleaned = str(artist_raw or "")
    for pattern in boilerplate:
        cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)
    match = re.search(
        r'([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+)',
        cleaned,
    )
    if match:
        return match.group(1)
    cleaned = cleaned.split('.')[0]
    return cleaned[:40].strip().rstrip(',;:')


def short_license_name(raw_license: str) -> str:
    """Convert a Commons license label to a compact standard name."""
    license_name = _plain(raw_license).strip()
    lowered = re.sub(r"\s+", " ", license_name.casefold())
    if lowered.startswith("creative commons"):
        lowered = re.sub(r"^creative commons\s*", "cc ", lowered)
    if lowered.startswith("cc by-sa"):
        return "CC BY-SA " + license_name.rsplit(" ", 1)[-1]
    if lowered.startswith("cc by"):
        return "CC BY " + license_name.rsplit(" ", 1)[-1]
    if lowered == "cc0":
        return "CC0"
    if lowered == "public domain":
        return "Public domain"
    return license_name


def _log_failure(query: str, reason: str) -> None:
    print(f"[IMAGE] Query '{query}' failed: {reason}.", file=sys.stderr, flush=True)


def validate_image_relevance(
    image_path: str,
    slide_heading: str,
    slide_body: str,
    scout_model: str,
) -> float:
    """Ask the Scout vision worker to score image relevance."""
    import ollama

    try:
        with open(image_path, "rb") as image_file:
            image_b64 = base64.b64encode(image_file.read()).decode()
        prompt = f"""Rate how relevant this image is to the following slide:

Slide heading: {slide_heading}
Slide body: {slide_body[:200]}

Image: [attached]

Answer with ONLY a number between 0 and 1:
- 1.0 = Perfect match (clearly shows the topic)
- 0.7 = Related (right theme, maybe wrong city)
- 0.4 = Loosely related (same category, wrong context)
- 0.0 = Wrong (off-topic)

Just the number, nothing else."""
        response = ollama.chat(
            model=scout_model,
            messages=[{"role": "user", "content": prompt, "images": [image_b64]}],
            options={"temperature": 0.0, "num_predict": 10},
        )
        text = str(response["message"]["content"]).strip()
        match = re.search(r"(?:0?\.\d+|[01]\.?0*)", text)
        if match:
            return max(0.0, min(1.0, float(match.group())))
    except Exception as error:
        print(f"[IMAGE-VALIDATE] Scout failed: {error}", file=sys.stderr)
    return 0.5


def _cache_dir() -> Path:
    if getattr(sys, "frozen", False):
        root = Path(os.getenv("APPDATA") or Path.home()) / "com.nogic.app"
        directory = root / "image_cache"
    else:
        directory = Path(__file__).resolve().parent / "data" / "image_cache"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _download(url: str, extension: str) -> Path:
    """Download one image into the cache, skipping an existing file."""
    path = _cache_dir() / (
        hashlib.sha256(url.encode("utf-8")).hexdigest()[:16] + "." + extension
    )
    if path.is_file() and path.stat().st_size > 0:
        return path
    try:
        with httpx.stream(
            "GET",
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=DOWNLOAD_TIMEOUT,
            follow_redirects=True,
        ) as response:
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            content_type = content_type.split(";")[0].strip().casefold()
            if content_type and content_type not in ALLOWED_MIME:
                raise ValueError(f"unexpected content type {content_type}")
            chunks: list[bytes] = []
            total = 0
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > MAX_BYTES:
                    raise ValueError("file exceeds 15 MB")
                chunks.append(chunk)
        if not chunks:
            raise ValueError("empty download")
        path.write_bytes(b"".join(chunks))
    except (httpx.HTTPError, OSError, ValueError) as error:
        raise RuntimeError(f"{type(error).__name__}: {error}") from error
    return path


def _attribution(page: dict[str, Any], info: dict[str, Any]) -> dict[str, str]:
    """Build the credits record from Commons extmetadata."""
    title = (
        _meta(info, "ObjectName")
        or _meta(info, "ImageDescription")
        or re.sub(r"^File:", "", str(page.get("title") or ""), flags=re.IGNORECASE)
        or "Untitled"
    )
    author = _meta(info, "Artist") or _meta(info, "Credit") or "Unknown author"
    license_name = _meta(info, "LicenseShortName") or "Free license"
    source_url = str(
        info.get("descriptionurl") or info.get("descriptionshorturl")
        or f"https://commons.wikimedia.org/wiki/{str(page.get('title') or '').replace(' ', '_')}"
    )
    raw_artist = author
    license_short = short_license_name(license_name)
    short_credit = f"Photo: {extract_short_credit(raw_artist)} · {license_short}"
    return {
        "title": title[:160], "author": author[:160], "license": license_name,
        "license_url": _meta(info, "LicenseUrl"), "source_url": source_url,
        "source_name": "Wikimedia Commons",
        "short_credit": short_credit,
    }


def fetch_attribution_from_url(url: str, image_path: str) -> dict[str, Any]:
    """Cache a user-selected image and preserve available source attribution."""
    source_url = url.strip()
    parsed = urlparse(source_url) if source_url else None
    if parsed and (parsed.scheme not in {"http", "https"} or not parsed.netloc):
        raise ValueError("The source URL must be an HTTP or HTTPS URL.")

    original = Path(image_path)
    if not original.is_file():
        raise ValueError("The selected image file does not exist.")
    extension = original.suffix.lower().lstrip(".")
    extensions = {"jpg", "jpeg", "png", "webp"}
    if extension not in extensions:
        raise ValueError("The selected image must be JPG, PNG, or WebP.")

    cache_dir = _cache_dir() / "user_supplied"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached_path = cache_dir / f"{uuid.uuid4().hex}.{extension}"
    shutil.copy2(original, cached_path)

    source_host = parsed.hostname.lower() if parsed and parsed.hostname else ""
    source_name = parsed.netloc.lower() if parsed else "User-supplied"
    title = Path(unquote(parsed.path)).name if parsed else original.name
    attribution: dict[str, Any] = {
        "title": title or original.name,
        "author": "User-supplied",
        "license": "Unknown — user confirmed",
        "license_url": None,
        "source_url": source_url or None,
        "source_name": source_name,
    }

    if parsed and source_host in {
        "commons.wikimedia.org",
        "www.commons.wikimedia.org",
    }:
        page_title = unquote(parsed.path.rsplit("/", 1)[-1]).replace("_", " ")
        if page_title and not page_title.casefold().startswith("file:"):
            page_title = f"File:{page_title}"
        if page_title:
            try:
                response = httpx.get(
                    API_URL,
                    params={
                        "action": "query",
                        "titles": page_title,
                        "prop": "imageinfo",
                        "iiprop": "extmetadata",
                        "format": "json",
                    },
                    headers={"User-Agent": USER_AGENT},
                    timeout=SEARCH_TIMEOUT,
                    follow_redirects=True,
                )
                response.raise_for_status()
                pages = response.json().get("query", {}).get("pages", {})
                page = next(iter(pages.values()), {})
                info_list = page.get("imageinfo", [])
                if info_list and isinstance(info_list[0], dict):
                    metadata = _attribution(page, info_list[0])
                    metadata["source_url"] = source_url
                    attribution = metadata
            except (httpx.HTTPError, OSError, ValueError, AttributeError) as error:
                print(
                    f"[IMAGE] Could not fetch Wikimedia attribution: {error}",
                    file=sys.stderr,
                    flush=True,
                )
    elif parsed and (
        source_host == "unsplash.com" or source_host.endswith(".unsplash.com")
    ):
        attribution["license"] = "Unsplash License"
        attribution["source_name"] = "Unsplash"
    elif parsed and (
        source_host == "pexels.com" or source_host.endswith(".pexels.com")
    ):
        attribution["license"] = "Pexels License"
        attribution["source_name"] = "Pexels"

    return {"path": str(cached_path.resolve()), "attribution": attribution}


def _fetch_image(
    query: str,
    design_token: dict[str, Any],
    target_location: str | None,
    *,
    relaxed: bool,
) -> dict[str, Any] | None:
    search = _search_terms(query, design_token, target_location)
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": f"{search} filetype:bitmap",
        "gsrlimit": 10,
        "gsrnamespace": 6,
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|size|mime",
        "iiurlwidth": 1600,
        "format": "json",
    }
    api_started = time.monotonic()
    try:
        response = httpx.get(
            API_URL,
            params=params,
            headers={"User-Agent": USER_AGENT},
            timeout=SEARCH_TIMEOUT,
            follow_redirects=True,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, OSError, ValueError) as error:
        print(
            f"[IMAGE] API call took {time.monotonic() - api_started:.2f}s",
            file=sys.stderr,
            flush=True,
        )
        _log_failure(query, f"network error ({type(error).__name__})")
        return None
    print(
        f"[IMAGE] API call took {time.monotonic() - api_started:.2f}s",
        file=sys.stderr,
        flush=True,
    )
    page, reason = _select(payload, target_location, relaxed=relaxed)
    if page is None:
        _log_failure(query, reason)
        return None
    info_list = page.get("imageinfo")
    info = info_list[0] if isinstance(info_list, list) and info_list else {}
    if not isinstance(info, dict):
        _log_failure(query, "no image metadata")
        return None
    mime = str(info.get("mime") or "").casefold()
    extension = ALLOWED_MIME.get(mime)
    image_url = str(info.get("thumburl") or info.get("url") or "").strip()
    if not extension or not image_url:
        _log_failure(query, "no downloadable image URL")
        return None
    download_started = time.monotonic()
    try:
        path = _download(image_url, extension)
    except (OSError, RuntimeError, ValueError) as error:
        print(
            f"[IMAGE] Download took {time.monotonic() - download_started:.2f}s",
            file=sys.stderr,
            flush=True,
        )
        _log_failure(query, f"download failed ({error})")
        return None
    print(
        f"[IMAGE] Download took {time.monotonic() - download_started:.2f}s",
        file=sys.stderr,
        flush=True,
    )
    if relaxed:
        print("[IMAGE] Used relaxed mode", file=sys.stderr, flush=True)
    return {"path": str(path.resolve()), "attribution": _attribution(page, info)}


def _fetch_strict(
    query: str,
    design_token: dict[str, Any],
    target_location: str | None,
) -> dict[str, Any] | None:
    return _fetch_image(query, design_token, target_location, relaxed=False)


def _fetch_relaxed(
    query: str,
    design_token: dict[str, Any],
    target_location: str | None,
) -> dict[str, Any] | None:
    return _fetch_image(query, design_token, target_location, relaxed=True)


def _search_wikimedia(
    query: str,
    design_token: dict[str, Any],
    target_location: str | None,
) -> list[dict[str, Any]]:
    search = _search_terms(query, design_token, target_location)
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": f"{search} filetype:bitmap",
        "gsrlimit": 10,
        "gsrnamespace": 6,
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|size|mime",
        "iiurlwidth": 1600,
        "format": "json",
    }
    try:
        response = httpx.get(
            API_URL,
            params=params,
            headers={"User-Agent": USER_AGENT},
            timeout=SEARCH_TIMEOUT,
            follow_redirects=True,
        )
        response.raise_for_status()
        pages = _pages(response.json())
    except (httpx.HTTPError, OSError, ValueError):
        return []
    return [
        page
        for page in pages
        if _filter_candidate(page, target_location, min_width=800, min_height=600, check_location=True)
    ][:10]


def _download_image(candidate: dict[str, Any]) -> str | None:
    info_list = candidate.get("imageinfo")
    info = info_list[0] if isinstance(info_list, list) and info_list else {}
    if not isinstance(info, dict):
        return None
    mime = str(info.get("mime") or "").casefold()
    extension = ALLOWED_MIME.get(mime)
    image_url = str(info.get("thumburl") or info.get("url") or "").strip()
    if not extension or not image_url:
        return None
    try:
        return str(_download(image_url, extension).resolve())
    except (OSError, RuntimeError, ValueError):
        return None


def fetch_wikimedia_image(
    query: str,
    design_token: dict[str, Any],
    target_location: str | None = None,
    slide_context: dict[str, str] | None = None,
    scout_model: str | None = None,
    min_relevance: float = 0.5,
    result_status: dict[str, str] | None = None,
) -> dict[str, Any] | None:
    """Fetch a strict Commons match, then retry with relaxed location/size filters."""
    query = str(query or "").strip()
    if result_status is not None:
        result_status["reason"] = "no_candidates"
    if not query:
        _log_failure(query, "empty query")
        return None

    if slide_context and scout_model:
        candidates = _search_wikimedia(query, design_token, target_location)
        if not candidates:
            return None
        scored: list[tuple[float, dict[str, Any], str]] = []
        for candidate in candidates[:3]:
            path = _download_image(candidate)
            if not path:
                continue
            score = validate_image_relevance(
                str(path),
                str(slide_context.get("heading") or ""),
                str(slide_context.get("body") or ""),
                scout_model,
            )
            title = str(candidate.get("title") or "")
            print(
                f"[IMAGE-VALIDATE] {title[:50]}: {score:.2f}",
                file=sys.stderr,
                flush=True,
            )
            time.sleep(0.5)
            scored.append((score, candidate, str(path)))
        scored.sort(key=lambda item: item[0], reverse=True)
        for score, candidate, path in scored:
            if score >= min_relevance:
                info_list = candidate.get("imageinfo")
                info = info_list[0] if isinstance(info_list, list) and info_list else {}
                title = str(candidate.get("title") or "")
                print(
                    f"[IMAGE-VALIDATE] Selected: {title[:50]} (score {score:.2f})",
                    file=sys.stderr,
                    flush=True,
                )
                return {
                    "path": path,
                    "attribution": _attribution(candidate, info),
                    "relevance_score": score,
                }
        if result_status is not None and scored:
            result_status["reason"] = "scout_rejected"
        print(
            f"[IMAGE-VALIDATE] No candidate scored >= {min_relevance}, falling back",
            file=sys.stderr,
            flush=True,
        )
        return None

    result = _fetch_strict(query, design_token, target_location)
    if result:
        return result
    print(
        f"[IMAGE] Strict fetch failed for '{query}', retrying with relaxed filters",
        file=sys.stderr,
        flush=True,
    )
    return _fetch_relaxed(query, design_token, target_location)
