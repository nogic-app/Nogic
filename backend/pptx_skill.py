"""Public entry point for structured PowerPoint skill generation."""

from __future__ import annotations

import hashlib
import logging
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path
from typing import Any

from worker_events import Emit, emit_worker_step

__all__ = ["dedupe_credits", "generate_pptx_skill"]

logger = logging.getLogger(__name__)

_PENDING_IMAGE_LOCK = threading.Lock()
_PENDING_IMAGE_RESPONSES: dict[
    str, tuple[threading.Event, dict[str, Any]]
] = {}

IMAGE_BLOCKS = {
    "hero_image_left",
    "hero_image_right",
    "hero_image_full_bleed_overlay",
}
IMAGE_KEYWORDS = (
    "image",
    "photo",
    "picture",
    "visual",
    "illustrat",
    "avec des",
    "بصور",
)

# Per-stage timeouts to prevent PPTX generation from hanging indefinitely.
STAGE_TIMEOUTS = {
    "supervisor_content": 240,
    "chart_generation": 30,
    "wikimedia_fetch": 15,
    "scout_validation": 10,
    "judge_validation": 30,
    "total_generation": 180,
}


def with_timeout(func, timeout_s, fallback):
    """Run ``func`` in a worker thread with a hard timeout.

    Returns ``fallback`` if ``func`` does not complete within ``timeout_s``.
    """
    with ThreadPoolExecutor(max_workers=1) as ex:
        future = ex.submit(func)
        try:
            return future.result(timeout=timeout_s)
        except FutureTimeout:
            print(
                f"[PPTX] TIMEOUT: {getattr(func, '__name__', str(func))} "
                f"exceeded {timeout_s}s, using fallback",
                file=sys.stderr,
                flush=True,
            )
            return fallback


def dedupe_credits(credits: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for credit in credits:
        match = re.match(r'"([^"]+)"', str(credit))
        key = match.group(1) if match else str(credit)
        key = re.sub(r"\W+", "", key.lower())
        key = "".join(sorted(key[:40]))
        if key not in seen:
            seen.add(key)
            result.append(credit)
    return result


def force_hero_blocks(
    content: dict[str, Any],
    user_query: str,
    max_hero: int = 2,
) -> dict[str, Any]:
    """Ensure image requests receive at most the tier's hero limit."""
    slides = content.get("slides")
    if not isinstance(slides, list):
        return content
    if not any(keyword in user_query.casefold() for keyword in IMAGE_KEYWORDS):
        return content

    from image_fetcher import extract_target_location

    def image_query() -> str:
        target_location = extract_target_location(user_query)
        if target_location:
            return f"{target_location.casefold()} landscape garden"
        return "landscape garden nature photo"

    hero_count = 0
    for slide in slides:
        if not isinstance(slide, dict) or "hero_image" not in str(
            slide.get("block") or ""
        ):
            continue
        if slide.get("block") in {"hero_image_left", "hero_image_right"}:
            hero_count += 1
        query = str(slide.get("image_query") or "").strip()
        words = re.findall(r"[a-z]+", query.casefold())
        slide["image_query"] = (
            " ".join(words[:5]) if len(words) >= 3 else image_query()
        )

    if hero_count > max_hero:
        print(
            f"[PPTX-DIAG] Downgrading hero blocks: {hero_count} -> {max_hero}",
            file=sys.stderr,
            flush=True,
        )
        kept = 0
        for slide in slides:
            if not isinstance(slide, dict):
                continue
            if "hero_image" not in str(slide.get("block") or ""):
                continue
            if kept >= max_hero:
                slide["block"] = "two_column_text"
                slide.pop("image_query", None)
            else:
                kept += 1
        hero_count = kept

    needed = max(0, max_hero - hero_count)
    if not needed:
        return content

    for index, slide in enumerate(slides):
        if needed <= 0:
            break
        if not isinstance(slide, dict):
            continue
        block = str(slide.get("block") or "").casefold()
        if "hero_image" in block or "title" in block or "credit" in block:
            continue
        slide["block"] = "hero_image_left"
        slide["image_query"] = image_query()
        slide.setdefault("body", slide.get("content", ""))
        needed -= 1

    while needed > 0:
        credit_index = next(
            (
                index
                for index, slide in enumerate(slides)
                if isinstance(slide, dict)
                and "credit" in str(slide.get("block") or "").casefold()
            ),
            len(slides),
        )
        target_location = extract_target_location(user_query)
        heading = (
            f"{target_location} Landscape" if target_location else "Landscape"
        )
        slides.insert(
            credit_index,
            {
                "block": "hero_image_left",
                "heading": heading,
                "image_query": image_query(),
            },
        )
        needed -= 1
    return content


def validate_query_location(
    content: dict[str, Any],
    target_location: str | None,
) -> dict[str, Any]:
    """Keep every generated image query tied to the requested place."""
    if not target_location:
        return content
    target = target_location.casefold()
    target_words = re.findall(r"[a-z]+", target)
    if not target_words:
        return content
    wrong_cities = (
        "rabat", "casablanca", "marrakech", "fes", "tangier", "agadir",
        "paris", "london", "berlin", "barcelona", "madrid", "rome", "cairo",
        "tunis", "algiers", "dubai", "tokyo", "new york", "athens", "venice",
        "florence", "vienna", "prague", "istanbul", "morocco", "france",
        "spain", "greece", "italy", "germany", "french", "spanish", "greek",
        "italian", "german",
    )
    slides = content.get("slides")
    if not isinstance(slides, list):
        return content
    for slide in slides:
        if not isinstance(slide, dict):
            continue
        query = str(slide.get("image_query") or "").casefold()
        if not query:
            continue
        original = query
        for city in wrong_cities:
            if city == target:
                continue
            query = re.sub(
                rf"(?<!\w){re.escape(city)}(?!\w)",
                target,
                query,
                flags=re.IGNORECASE,
            )
        words = list(dict.fromkeys(re.findall(r"[a-z]+", query)))
        if not all(word in words for word in target_words):
            words = [word for word in words if word not in target_words]
            words = words[: max(0, 5 - len(target_words))] + target_words
        query = " ".join(words[:5])
        if query != original:
            print(
                f"[PPTX-DIAG] Fixing city mismatch: '{original}' → "
                f"'{query}'",
                file=sys.stderr,
                flush=True,
            )
            slide["image_query"] = query
    return content


def _fallback_hero_body(
    heading: str,
    language: str,
    target_location: str | None,
) -> str:
    place = target_location or "Rabat"
    if language == "fr":
        return f"Découvrez {heading.lower()} à {place}."
    if language == "ar":
        return f"اكتشف {heading} في {place}."
    if language == "es":
        return f"Descubra {heading.lower()} en {place}."
    return f"Discover {heading.lower()} in {place}."


def fill_missing_body(
    slide: dict[str, Any],
    language: str,
    supervisor: str | None,
    ollama: Any,
    target_location: str | None = None,
) -> str:
    """Ask the Supervisor for concise, specific copy before using a fallback."""
    heading = str(slide.get("heading") or "").strip() or "this landscape"
    if supervisor:
        prompt = (
            f'Write 2 concise sentences in {language} about "{heading}" for a '
            "landscape architecture presentation. Be specific and mention "
            "1-2 concrete details, not generic statements. Output only the "
            "sentences, no preamble."
        )
        try:
            response = ollama.chat(
                model=supervisor,
                messages=[{"role": "user", "content": prompt}],
                think=False,
                options={"num_predict": 256, "temperature": 0.2},
                stream=False,
            )
            message = (
                response.get("message", {})
                if isinstance(response, dict)
                else getattr(response, "message", None)
            )
            raw = (
                message.get("content", "")
                if isinstance(message, dict)
                else getattr(message, "content", "")
            )
            text = re.sub(
                r"^(?:Sure|Here(?:\s+are)?|Voici|Certainement)"
                r"[,.!]?\s*",
                "",
                str(raw).strip(),
                flags=re.IGNORECASE,
            ).strip()
            if text:
                return text[:400]
            raise ValueError("Supervisor returned empty hero body text.")
        except Exception as error:  # noqa: BLE001 - a local fallback remains available
            print(
                f"[PPTX-DIAG] Hero body generation failed: {error}",
                file=sys.stderr,
                flush=True,
            )
    else:
        print(
            "[PPTX-DIAG] Hero body generation skipped: no Supervisor model.",
            file=sys.stderr,
            flush=True,
        )
    return _fallback_hero_body(heading, language, target_location)


def _ensure_hero_bodies(
    content: dict[str, Any],
    supervisor: str | None,
    ollama: Any,
    language: str,
    target_location: str | None = None,
) -> None:
    """Fill short or missing hero bodies with Supervisor-generated copy."""
    slides = content.get("slides")
    if not isinstance(slides, list):
        return
    missing = [
        slide
        for slide in slides
        if isinstance(slide, dict)
        and "hero_image" in str(slide.get("block") or "")
        and len(str(slide.get("body", slide.get("content", ""))).strip()) < 40
    ]
    if not missing:
        return
    for slide in missing:
        body = str(slide.get("body", slide.get("content", ""))).strip()
        if len(body) >= 40:
            continue
        heading = str(slide.get("heading") or "ce paysage").strip()
        print(
            f"[PPTX-DIAG] Hero slide missing body, retrying: {heading}",
            file=sys.stderr,
            flush=True,
        )
        slide["body"] = fill_missing_body(
            slide, language, supervisor, ollama, target_location
        )


def detect_request_language(query: str) -> str:
    """Detect the language the user explicitly asked for, then the text itself."""
    text = str(query or "")
    if re.search(r"[؀-ۿ]", text):
        return "ar"
    lowered = f" {text.casefold()} "
    # Explicit output-language instructions win over the language of the brief.
    # "Write in French" must beat the English words around it, and the old
    # heuristic treated the English word "presentation" as French.
    explicit = (
        ("fr", ("french", "français", "francais")),
        ("ar", ("arabic", "arabe")),
        ("es", ("spanish", "espagnol", "español", "espanol")),
        ("en", ("english", "anglais")),
    )
    for code, markers in explicit:
        if any(re.search(rf"\b{re.escape(marker)}\b", lowered) for marker in markers):
            return code
    french_words = (
        " le ", " la ", " les ", " de ", " du ", " des ", " et ",
        " pour ", " avec ", " dans ", " une ", " un ", " sur ",
        " paysage ", " présentation ", " végétal ", " projet ",
    )
    spanish_words = (" el ", " los ", " las ", " para ", " con ", " proyecto ")
    if any(word in lowered for word in french_words):
        return "fr"
    if any(word in lowered for word in spanish_words):
        return "es"
    return "en"


def detect_topic(query: str) -> str:
    """Return a coarse routing intent for presentation topic selection."""
    lowered = str(query or "").casefold()
    if any(word in lowered for word in ("plant", "plante", "flora", "vegetaux", "végétaux")):
        return "plants"
    if any(word in lowered for word in ("landscape in", "paysage", "landscape", "city", "ville", "rabat", "site")):
        return "sites"
    if any(word in lowered for word in ("law", "legal", "droit", "zoning", "permit", "permis")):
        return "law"
    if any(word in lowered for word in ("data", "statistics", "statistiques", "comparison", "comparaison")):
        return "data"
    if any(word in lowered for word in ("process", "design", "workflow", "principes", "méthodologie")):
        return "process"
    return "general"


def _first_heading_language(content: dict[str, Any]) -> str:
    slides = content.get("slides")
    if not isinstance(slides, list):
        return "en"
    for slide in slides:
        if isinstance(slide, dict):
            heading = str(slide.get("heading") or "").strip()
            if heading:
                return detect_request_language(heading)
    return "en"


def _slide_plant_name(slide: dict[str, Any]) -> str | None:
    """Return the Latin name when a slide is about one specific plant."""
    plants = slide.get("plants")
    if isinstance(plants, list):
        for plant in plants:
            if isinstance(plant, dict):
                latin = str(plant.get("latin_name") or "").strip()
                if latin:
                    return latin
    text = " ".join(
        str(slide.get(key) or "")
        for key in ("heading", "subheading", "body", "caption")
    )
    try:
        from pptx_plants import plant_csv_rows

        rows = plant_csv_rows()
    except Exception:  # noqa: BLE001 - fallback visuals are best-effort
        rows = {}
    lowered = text.casefold()
    for key, row in rows.items():
        if key and key in lowered:
            return str(row.get("latin_name") or key)
    match = re.search(r"\b([A-Z][a-z]{2,})\s+([a-z]{3,})\b", text)
    if match and f"{match.group(1)} {match.group(2)}".casefold() in rows:
        return f"{match.group(1)} {match.group(2)}"
    return None


def _verified_plant_data(slides: list[Any]) -> list[dict[str, Any]]:
    from plant_search import load_plants

    verified_by_name = {
        str(plant.get("latin_name") or "").strip().casefold(): plant
        for plant in load_plants()
    }
    used_names: set[str] = set()
    sources: list[dict[str, Any]] = []
    for slide in slides:
        if not isinstance(slide, dict) or not isinstance(slide.get("plants"), list):
            continue
        for plant in slide["plants"]:
            if not isinstance(plant, dict):
                continue
            latin_name = str(plant.get("latin_name") or "").strip()
            normalized_name = latin_name.casefold()
            record = verified_by_name.get(normalized_name)
            if not latin_name or not record or normalized_name in used_names:
                continue
            source_url = str(record.get("source_url") or "").strip()
            if not source_url:
                continue
            used_names.add(normalized_name)
            sources.append(
                {
                    "latin_name": str(record.get("latin_name") or latin_name),
                    "source_name": str(record.get("source_name") or ""),
                    "source_url": source_url,
                }
            )
    return sources


def _cross_reference_plant_sources(content: dict[str, Any]) -> None:
    """Attach verified database provenance to every plant returned by the Supervisor."""
    from plant_search import load_plants

    rag_plants = load_plants()
    by_latin = {
        str(plant.get("latin_name") or "").strip().casefold(): plant
        for plant in rag_plants
    }
    slides = content.get("slides")
    if not isinstance(slides, list):
        return
    for slide in slides:
        if not isinstance(slide, dict) or not isinstance(slide.get("plants"), list):
            continue
        for plant in slide["plants"]:
            if not isinstance(plant, dict):
                continue
            latin = str(plant.get("latin_name") or "").strip().casefold()
            match = by_latin.get(latin)
            if match:
                plant["source_url"] = str(match.get("source_url") or "").strip()
                plant["source_name"] = str(
                    match.get("source_name") or "Verified table"
                ).strip()


def generate_image_description(
    heading: str,
    body: str,
    supervisor: str | None = None,
    ollama: Any = None,
) -> str:
    """Ask the Supervisor for a short photo description, falling back to heading."""
    if supervisor and ollama is not None:
        try:
            response = ollama.chat(
                model=supervisor,
                messages=[
                    {
                        "role": "user",
                        "content": (
                            "Write 3-8 English words describing what photograph "
                            "would best illustrate this slide. Output only the "
                            f"description. Heading: {heading}. Body: {body[:300]}"
                        ),
                    }
                ],
                options={"temperature": 0.2, "num_predict": 32},
            )
            description = str(response["message"]["content"]).strip().strip('"')
            words = re.findall(r"\b[\w'-]+\b", description)
            if 3 <= len(words) <= 8:
                return description
        except Exception as error:  # noqa: BLE001 - preserve a useful fallback
            print(
                f"[PPTX] Image description failed: {type(error).__name__}: {error}",
                file=sys.stderr,
                flush=True,
            )
    return heading.strip()


def respond_pptx_image(
    generation_id: str,
    response: str,
    image_path: str | None = None,
    source_url: str = "",
) -> bool:
    """Resolve the user response for a presentation waiting on an image."""
    if response not in {"attach", "skip"}:
        raise ValueError("The image response must be attach or skip.")
    if response == "attach":
        if not isinstance(image_path, str) or not image_path.strip():
            raise ValueError("An image_path is required when attaching an image.")
        from image_fetcher import fetch_attribution_from_url

        image = fetch_attribution_from_url(source_url, image_path)
        resolved = {"action": "attached", **image}
    else:
        resolved = {"action": "skip"}

    with _PENDING_IMAGE_LOCK:
        pending = _PENDING_IMAGE_RESPONSES.get(generation_id)
        if pending is None:
            raise ValueError("This presentation is no longer waiting for an image.")
        event, user_response = pending
        user_response.update(resolved)
        event.set()
    return True


def _request_user_image(
    *,
    generation_id: str,
    slide_index: int,
    heading: str,
    body: str,
    query: str,
    reason: str,
    supervisor: str | None,
    ollama: Any,
    emit_event: Emit | None,
    req_id: Any,
) -> dict[str, Any] | None:
    if emit_event is None or req_id is None:
        return None
    pause_event = threading.Event()
    user_response: dict[str, Any] = {}
    with _PENDING_IMAGE_LOCK:
        _PENDING_IMAGE_RESPONSES[generation_id] = (pause_event, user_response)
    description = generate_image_description(heading, body, supervisor, ollama)
    try:
        emit_worker_step(
            emit_event,
            req_id,
            "Scout",
            f"No suitable image for '{heading}'. Waiting for user...",
        )
        emit_event(
            {
                "type": "pptx_image_required",
                "id": req_id,
                "generation_id": generation_id,
                "slide_index": slide_index + 1,
                "slide_heading": heading,
                "image_description": description,
                "image_query_attempted": query,
                "reason": reason,
            }
        )
        if not pause_event.wait(timeout=300):
            print(
                f"[PPTX] Image response timed out for generation {generation_id}.",
                file=sys.stderr,
                flush=True,
            )
            return None
        return user_response
    finally:
        with _PENDING_IMAGE_LOCK:
            if _PENDING_IMAGE_RESPONSES.get(generation_id) == (
                pause_event,
                user_response,
            ):
                del _PENDING_IMAGE_RESPONSES[generation_id]


def _attach_slide_images(
    content: dict[str, Any],
    token: dict[str, Any],
    output_dir: str,
    log: Any,
    target_location: str | None = None,
    supervisor: str | None = None,
    ollama: Any = None,
    emit_event: Emit | None = None,
    req_id: Any = None,
    interactive: bool = False,
) -> tuple[list[dict[str, Any]], int]:
    """Fill hero image slots from Commons, else with procedural Pillow art."""
    from model_capabilities import get_overall_tier

    caps = get_overall_tier()
    use_scout_validation = bool(caps["capabilities"]["scout_image_validation"])
    scout_model = str(caps["workers"]["scout"]["model"] or "")
    slides = content.get("slides")
    if not isinstance(slides, list):
        return [], 0
    targets = [
        (slide_index, slide)
        for slide_index, slide in enumerate(slides)
        if isinstance(slide, dict)
        and slide.get("block") in IMAGE_BLOCKS
        and str(slide.get("image_query") or "").strip()
        and not (
            isinstance(slide.get("image"), str) and os.path.isfile(slide["image"])
        )
    ]
    if not targets:
        return [], 0
    from image_fetcher import fetch_wikimedia_image, format_image_credit, has_internet
    from pillow_images import generate_abstract_background, generate_plant_silhouette

    online = has_internet()
    credits: list[dict[str, Any]] = []
    procedural = 0
    used_image_hashes: set[str] = set()
    used_queries: set[str] = set()
    generation_id = str(req_id) if req_id is not None else ""
    for request_index, (slide_index, slide) in enumerate(targets):
        query = str(slide.get("image_query") or "").strip()
        if query.casefold() in used_queries:
            query = f"{query} garden landscape"
            slide["image_query"] = query
            print(
                f"[PPTX-DIAG] Duplicate query detected, augmenting: {query}",
                file=sys.stderr,
                flush=True,
            )
        used_queries.add(query.casefold())
        result = None
        result_status = {"reason": "no_candidates"}
        if online:
            if request_index:
                time.sleep(0.5)
            print(
                f"[PPTX-DIAG] Fetching image for slide {slide_index}: "
                f"query='{query}'",
                file=sys.stderr,
                flush=True,
            )
            if use_scout_validation:
                from model_capabilities import get_overall_tier

                current_caps = get_overall_tier()
                result = fetch_wikimedia_image(
                    query,
                    token,
                    target_location,
                    slide_context={
                        "heading": str(slide.get("heading") or ""),
                        "body": str(slide.get("body") or ""),
                    },
                    scout_model=str(current_caps["workers"]["scout"]["model"]),
                    min_relevance=0.5,
                    result_status=result_status,
                )
            else:
                result = fetch_wikimedia_image(
                    query, token, target_location, result_status=result_status
                )
            if result:
                image_path = Path(str(result["path"]))
                try:
                    image_hash = hashlib.sha256(image_path.read_bytes()).hexdigest()
                except OSError:
                    image_hash = hashlib.sha256(
                        str(result["attribution"].get("source_url") or str(image_path)).encode()
                    ).hexdigest()
                if image_hash in used_image_hashes:
                    print(
                        "[PPTX-DIAG] Duplicate image detected, retrying with "
                        "a reworded query",
                        file=sys.stderr,
                        flush=True,
                    )
                    retry_query = f"{query} alternative angle"
                    if use_scout_validation:
                        result = fetch_wikimedia_image(
                            retry_query,
                            token,
                            target_location,
                            slide_context={
                                "heading": str(slide.get("heading") or ""),
                                "body": str(slide.get("body") or ""),
                            },
                            scout_model=scout_model,
                            min_relevance=0.5,
                            result_status=result_status,
                        )
                    else:
                        result = fetch_wikimedia_image(
                            retry_query,
                            token,
                            target_location,
                            result_status=result_status,
                        )
                    if result:
                        retry_path = Path(str(result["path"]))
                        try:
                            retry_hash = hashlib.sha256(retry_path.read_bytes()).hexdigest()
                        except OSError:
                            retry_hash = hashlib.sha256(
                                str(
                                    result["attribution"].get("source_url")
                                    or str(retry_path)
                                ).encode()
                            ).hexdigest()
                        if retry_hash in used_image_hashes:
                            print(
                                "[PPTX-DIAG] Duplicate image detected, using "
                                "procedural fallback",
                                file=sys.stderr,
                                flush=True,
                            )
                            result = None
                        else:
                            image_hash = retry_hash
                if result:
                    used_image_hashes.add(image_hash)
            if result:
                print(
                    f"[PPTX-DIAG] Slide {slide_index}: fetched {result['path']}",
                    file=sys.stderr,
                    flush=True,
                )
            else:
                print(
                    f"[PPTX-DIAG] Slide {slide_index}: "
                    "Wikimedia returned None, using fallback",
                    file=sys.stderr,
                    flush=True,
                )
        else:
            result_status["reason"] = "offline"
            print(
                f"[PPTX-DIAG] Slide {slide_index}: offline, "
                "using procedural fallback",
                file=sys.stderr,
                flush=True,
            )
        if result:
            slide["image"] = slide["image_path"] = result["path"]
            slide["image_attribution"] = result["attribution"]
            slide["image_credit"] = format_image_credit(result["attribution"])
            slide["short_credit"] = result["attribution"].get("short_credit", "")
            credits.append(result["attribution"])
            log(f"Image fetched for {slide.get('block')}: {query}")
            continue
        user_image = _request_user_image(
            generation_id=generation_id,
            slide_index=slide_index,
            heading=str(slide.get("heading") or "").strip() or "this slide",
            body=str(slide.get("body") or ""),
            query=query,
            reason=result_status["reason"],
            supervisor=supervisor,
            ollama=ollama,
            emit_event=emit_event if interactive else None,
            req_id=req_id,
        )
        if user_image and user_image.get("action") == "attached":
            image_path = str(user_image["path"])
            attribution = user_image["attribution"]
            slide["image"] = slide["image_path"] = image_path
            slide["image_attribution"] = attribution
            slide["image_credit"] = format_image_credit(attribution)
            slide["short_credit"] = attribution.get("short_credit", "")
            credits.append(attribution)
            log(f"User-supplied image used for {slide.get('block')}.")
            continue
        latin = _slide_plant_name(slide)
        try:
            if latin:
                path = generate_plant_silhouette(latin, token, output_dir)
                kind = "plant silhouette"
            else:
                path = generate_abstract_background(token, output_dir)
                kind = "abstract background"
            slide["image"] = slide["image_path"] = path
            procedural += 1
            log(f"Procedural {kind} for {slide.get('block')}.")
        except Exception as error:  # noqa: BLE001 - the slot collapses instead
            log(f"Procedural visual failed ({type(error).__name__}): {error}")
    return credits, procedural


def _merge_image_credits(
    content: dict[str, Any],
    attributions: list[dict[str, Any]],
    procedural_count: int,
) -> None:
    """Append image credits without replacing the existing source credits."""
    from image_fetcher import format_image_credit
    from pptx_primitives import strings

    slides = content.get("slides")
    if not isinstance(slides, list):
        return
    slide = next(
        (
            item
            for item in slides
            if isinstance(item, dict) and item.get("block") == "credits_sources"
        ),
        None,
    )
    if slide is None:
        if not attributions:
            return
        slide = {"block": "credits_sources", "heading": "Credits / Sources"}
        slides.append(slide)
    existing = strings(slide.get("image_credits", []))
    lines = [
        line
        for line in (format_image_credit(item) for item in attributions)
        if line and line not in existing
    ]
    if lines:
        existing.extend(lines)
    existing = dedupe_credits(existing)
    if procedural_count and not attributions:
        note = "All visuals generated procedurally by Nogic. No external images used."
    elif procedural_count:
        note = "Procedural visuals generated locally by Nogic."
    else:
        note = ""
    if note and note not in existing:
        existing.append(note)
    if existing:
        slide["image_credits"] = existing


def generate_pptx_skill(
    query: str,
    chat_context: list[dict[str, Any]],
    content: dict[str, Any] | None = None,
    model: str | None = None,
    output_dir: str | None = None,
    rag_context: str | None = None,
    template_id: str | None = None,
    emit_event: Emit | None = None,
    req_id: Any = None,
    session_id: str | None = None,
    interactive: bool = False,
) -> dict[str, Any]:
    """Select a design, generate or accept slide content, then render a PPTX."""
    from model_capabilities import get_overall_tier

    caps = get_overall_tier()
    tier = int(caps["tier"])
    workers = caps["workers"]
    supervisor = workers["supervisor"]
    architect = workers["architect"]
    judge = workers["judge"]
    scout = workers["scout"]
    # The Architect builds the deck structure; record the route up front so
    # the worker trace is complete even when content generation is slow.
    emit_worker_step(emit_event, req_id, "Architect", "Building presentation...")
    print(
        f"[PPTX] Quality tier: {caps['tier_label']} (score {tier}/3) — "
        f"Supervisor: {supervisor['size_b'] if supervisor['size_b'] is not None else 'none'}B, "
        f"Architect: {architect['size_b'] if architect['size_b'] is not None else 'none'}B, "
        f"Judge: {judge['size_b'] if judge['size_b'] is not None else 'none'}B, "
        f"Scout: {scout['size_b'] if scout['size_b'] is not None else 'none'}",
        file=sys.stderr,
        flush=True,
    )
    use_scout_validation = bool(caps["capabilities"]["scout_image_validation"])
    if use_scout_validation:
        print(
            f"[PPTX-DIAG] Scout image validation: enabled (tier {tier})",
            file=sys.stderr,
            flush=True,
        )
    else:
        print(
            f"[PPTX-DIAG] Scout image validation: skipped "
            f"(tier {tier}, Scout installed={scout['size_b'] is not None})",
            file=sys.stderr,
            flush=True,
        )
    user_wants_images = any(kw in str(query).casefold() for kw in IMAGE_KEYWORDS)
    query_language = detect_request_language(query)
    print(f"[PPTX] Query language: {query_language}", file=sys.stderr)
    print(f"[PPTX] Query wants images: {user_wants_images}", file=sys.stderr)
    print(f"[PPTX] Detected topic: {detect_topic(query)}", file=sys.stderr)
    import ollama

    from db import get_settings
    from document_context import document_identity
    from image_fetcher import extract_target_location
    from pptx_chart_grounder import (
        _architect_chart_spec,
        _has_valid_chart,
        _strip_ungrounded_charts,
    )
    from pptx_content_parser import (
        _content_from_response,
        _normalize_deck,
        _title_from_query,
        normalize_plant,
    )
    from pptx_generator import generate_pptx
    from pptx_judge import (
        JUDGE_MODEL_DEFAULT,
        _ensure_credits_slide,
        judge_and_retry_content,
    )
    from pptx_plants import ensure_plant_slide
    from pptx_prompt_builder import _retrieve_rag_context, build_content_prompt
    from pptx_sections import (
        ensure_outline,
        ensure_plant_heading,
        ensure_visual_slide,
    )
    from pptx_slide_planner import (
        _ensure_chart_slide,
        order_slides,
        template_block_plan,
    )
    from template_registry import (
        apply_design_token,
        resolve_template_id,
        select_template,
    )
    from worker_context import write_scratchpad
    from worker_models import resolve_judge_model, resolve_supervisor_model

    target_location = extract_target_location(query)
    print(
        f"[PPTX-DIAG] Target location: {target_location}",
        file=sys.stderr,
        flush=True,
    )

    def log(message: str) -> None:
        print(f"[PPTX] {message}", file=__import__("sys").stderr)

    def record_supervisor_draft(deck: dict[str, Any]) -> None:
        if not session_id:
            return
        deck_slides = deck.get("slides")
        deck_slides = deck_slides if isinstance(deck_slides, list) else []
        slide_data = [slide for slide in deck_slides if isinstance(slide, dict)]
        blocks = sorted(
            {str(slide["block"]) for slide in slide_data if slide.get("block")}
        )
        charts = sum(1 for slide in slide_data if slide.get("chart_spec"))
        images = sum(1 for slide in slide_data if slide.get("image_query"))
        write_scratchpad(
            session_id,
            "supervisor",
            f"Drafted {len(slide_data)} slides about {detect_topic(query)} in "
            f"{query_language}. Blocks: {', '.join(blocks) or 'none'}. Next: "
            f"Architect should render {charts} charts and {images} images.",
        )

    total_start = time.monotonic()
    template = resolve_template_id(template_id, "pptx") or select_template(query, "pptx")
    resolved_template = apply_design_token(template)
    block_plan = template_block_plan(template)
    raw_supervisor = model or get_settings().get("activeModel")
    supervisor = (
        raw_supervisor.strip()
        if isinstance(raw_supervisor, str) and raw_supervisor.strip()
        else None
    )
    if supervisor is not None or content is None:
        supervisor = resolve_supervisor_model(supervisor)
    if content is None and supervisor is None:
        raise RuntimeError("Choose an active model before generating a presentation.")
    configured_judge = (
        str(get_settings().get("worker_judge_model") or "").strip()
        or JUDGE_MODEL_DEFAULT
    )
    judge_model = resolve_judge_model(configured_judge)
    step_start = time.monotonic()
    if rag_context is None:
        rag_context = _retrieve_rag_context(query) or None
    log(f"Step 1/5: RAG retrieval ({time.monotonic() - step_start:.1f}s)")

    chart_event_sent = False
    used_static_fallback = False

    def finalize_chart(deck: dict[str, Any]) -> None:
        nonlocal chart_event_sent
        _normalize_deck(deck, query)
        slides = deck.get("slides")
        if isinstance(slides, list):
            for slide in slides:
                if not isinstance(slide, dict):
                    continue
                plants = slide.get("plants")
                if isinstance(plants, list):
                    slide["plants"] = [
                        normalize_plant(plant)
                        if isinstance(plant, dict)
                        else plant
                        for plant in plants
                    ]
        ensure_plant_slide(deck, template, query, _title_from_query(query), log)
        _strip_ungrounded_charts(deck, rag_context)
        spec = None
        if supervisor and not used_static_fallback and not _has_valid_chart(deck):
            spec = _architect_chart_spec(
                supervisor, template, query, rag_context, session_id
            )
        _ensure_chart_slide(deck, template, query, spec)
        _ensure_credits_slide(deck, template)
        validate_query_location(deck, target_location)
        slides = deck.get("slides")
        chart_count = (
            sum(
                1
                for slide in slides
                if isinstance(slide, dict) and slide.get("chart_spec")
            )
            if isinstance(slides, list)
            else 0
        )
        if chart_count and not chart_event_sent:
            emit_worker_step(
                emit_event,
                req_id,
                "Architect",
                f"Rendering {chart_count} chart"
                f"{'s' if chart_count > 1 else ''}...",
            )
            chart_event_sent = True
        order_slides(deck.get("slides"), block_plan)

    prompt = ""
    context_messages: list[dict[str, str]] = []
    step_start = time.monotonic()
    if content is None:
        prompt = build_content_prompt(
            template,
            query,
            rag_context,
            block_plan,
            session_id,
            language=query_language,
        )
        history = chat_context[-7:]
        latest = history[-1] if history and isinstance(history[-1], dict) else None
        if latest and latest.get("role") == "user" and latest.get("content") == query:
            history = history[:-1]
        context_messages = [
            {"role": item["role"], "content": item["content"]}
            for item in history[-6:]
            if isinstance(item, dict)
            and item.get("role") in {"user", "assistant"}
            and isinstance(item.get("content"), str)
        ]
        messages = [
            {"role": "system", "content": prompt},
            *context_messages,
            {"role": "user", "content": query},
        ]
        def _supervisor_chat() -> Any:
            return ollama.chat(
                model=supervisor,
                messages=messages,
                think=False,
                format="json",
                options={"num_predict": 4096, "temperature": 0.1, "num_ctx": 16384},
                stream=False,
            )

        response = with_timeout(
            _supervisor_chat,
            STAGE_TIMEOUTS["supervisor_content"],
            fallback=None,
        )
        if response is None:
            used_static_fallback = True
            logger.warning("[PPTX] FALLBACK: starting static content generation")
            try:
                content = {
                    "slides": [
                        {
                            "block": "title",
                            "heading": _title_from_query(query),
                        }
                    ]
                }
                slides = content["slides"]
                logger.warning(
                    "[PPTX] FALLBACK: content generated, %d slides",
                    len(slides),
                )
                logger.warning("[PPTX] FALLBACK: skipping _supervisor_chat retry")
            except Exception as exc:
                logger.error("[PPTX] FALLBACK failed: %s", exc, exc_info=True)
                raise
        else:
            content = _content_from_response(response)
        record_supervisor_draft(content)
        slides = content.get("slides", [])
        slide_count = len(slides) if isinstance(slides, list) else 0
        emit_worker_step(
            emit_event,
            req_id,
            "Supervisor",
            f"Drafting {slide_count} slides...",
        )
        print(
            f"[PPTX-DIAG] Total slides: {slide_count}",
            file=sys.stderr,
            flush=True,
        )
        if isinstance(slides, list):
            for index, slide in enumerate(slides):
                if not isinstance(slide, dict):
                    continue
                block = slide.get("block", "?")
                has_img = "image_query" in slide
                has_spec = "chart_spec" in slide
                print(
                    f"[PPTX-DIAG] Slide {index}: block={block} "
                    f"image_query={has_img} chart_spec={has_spec}",
                    file=sys.stderr,
                    flush=True,
                )
        finalize_chart(content)
        detected_heading_language = _first_heading_language(content)
        if query_language != detected_heading_language and not used_static_fallback:
            print("[PPTX] WARNING: language mismatch", file=sys.stderr)
            retry_messages = [
                {
                    "role": "system",
                    "content": (
                        prompt
                        + f"\nOutput ONLY {query_language}. "
                        "Any English text will be rejected."
                    ),
                },
                *context_messages,
                {"role": "user", "content": query},
            ]
            def _retry_chat() -> Any:
                return ollama.chat(
                    model=supervisor,
                    messages=retry_messages,
                    think=False,
                    format="json",
                    options={"num_predict": 4096, "temperature": 0.1, "num_ctx": 16384},
                    stream=False,
                )

            retry = with_timeout(
                _retry_chat,
                STAGE_TIMEOUTS["supervisor_content"],
                fallback=None,
            )
            if retry is None:
                content = {"slides": []}
            else:
                content = _content_from_response(retry)
            record_supervisor_draft(content)
            finalize_chart(content)
        log(f"Step 2/5: LLM content generation ({time.monotonic() - step_start:.1f}s)")
    else:
        record_supervisor_draft(content)
        finalize_chart(content)
        log("Step 2/5: LLM content generation (0.0s, pre-supplied content)")

    slides = content.get("slides")
    if not isinstance(slides, list):
        slides = []
    hero_count = sum(
        1 for slide in slides
        if isinstance(slide, dict) and slide.get("block") in IMAGE_BLOCKS
    )
    plant_block_count = sum(
        1 for slide in slides
        if isinstance(slide, dict) and slide.get("block") == "plant_card_grid"
    )
    image_query_count = sum(
        1 for slide in slides
        if isinstance(slide, dict) and str(slide.get("image_query") or "").strip()
    )
    matched_image_keywords = [
        keyword for keyword in IMAGE_KEYWORDS if keyword in str(query).casefold()
    ]
    print(
        f"[PPTX-DIAG] user_wants_images={user_wants_images} "
        f"(matched: {matched_image_keywords})",
        file=sys.stderr,
        flush=True,
    )
    previous_hero_count = hero_count
    from model_capabilities import get_overall_tier

    max_hero = int(get_overall_tier()["capabilities"]["max_hero_images"])
    content = force_hero_blocks(content, str(query), max_hero)
    ensure_visual_slide(content, template, str(query), query_language, log)
    ensure_plant_heading(content, query_language)
    validate_query_location(content, target_location)
    slides = content.get("slides")
    if not isinstance(slides, list):
        slides = []
    hero_count = sum(
        1 for slide in slides
        if isinstance(slide, dict) and "hero_image" in str(slide.get("block") or "")
    )
    print(
        f"[PPTX-DIAG] Forced {hero_count - previous_hero_count} hero blocks",
        file=sys.stderr,
        flush=True,
    )
    hero_blocks = [
        slide
        for slide in slides
        if isinstance(slide, dict) and "hero_image" in str(slide.get("block") or "")
    ]
    print(
        f"[PPTX-DIAG] hero_blocks after force-check: {len(hero_blocks)}",
        file=sys.stderr,
        flush=True,
    )
    image_query_count = sum(
        1 for slide in slides
        if isinstance(slide, dict) and str(slide.get("image_query") or "").strip()
    )
    print(f"[PPTX] Slides: {len(slides)}", file=sys.stderr)
    print(f"[PPTX] Hero blocks: {hero_count}", file=sys.stderr)
    print(f"[PPTX] Plant blocks: {plant_block_count}", file=sys.stderr)
    print(f"[PPTX] image_queries found: {image_query_count}", file=sys.stderr)
    def _fill_hero_bodies() -> None:
        _ensure_hero_bodies(
            content, supervisor, ollama, query_language, target_location
        )

    if not used_static_fallback:
        with_timeout(
            _fill_hero_bodies,
            STAGE_TIMEOUTS["supervisor_content"],
            fallback=None,
        )
    _cross_reference_plant_sources(content)
    destination = output_dir or os.path.join(
        os.path.expanduser("~"), "Documents", "Nogic Exports"
    )
    identity = document_identity(get_settings())
    image_started = time.monotonic()
    hero_count = sum(
        1
        for slide in slides
        if isinstance(slide, dict) and "hero_image" in str(slide.get("block") or "")
    )
    if hero_count:
        emit_worker_step(
            emit_event,
            req_id,
            "Scout",
            f"Fetching {hero_count} image{'s' if hero_count > 1 else ''}...",
        )
    def _fetch_images() -> tuple[list[dict[str, Any]], int]:
        return _attach_slide_images(
            content,
            resolved_template,
            destination,
            log,
            target_location,
            supervisor,
            ollama,
            emit_event,
            req_id,
            interactive,
        )

    attributions, procedural = with_timeout(
        _fetch_images,
        STAGE_TIMEOUTS["wikimedia_fetch"] * 3,
        fallback=([], 0),
    )
    print(
        f"[PPTX] Wikimedia: {len(attributions)} photos fetched",
        file=sys.stderr,
    )
    print(
        f"[PPTX] Procedural: {procedural} fallbacks used",
        file=sys.stderr,
    )
    _merge_image_credits(content, attributions, procedural)
    log(f"Image fetch ({time.monotonic() - image_started:.1f}s)")
    chart_specs = [
        slide.get("chart_spec")
        for slide in slides
        if isinstance(slide, dict) and isinstance(slide.get("chart_spec"), dict)
    ]
    if session_id:
        chart_types = sorted(
            {
                str(chart.get("type"))
                for chart in chart_specs
                if isinstance(chart.get("type"), str)
            }
        )
        write_scratchpad(
            session_id,
            "architect",
            f"Rendered {len(chart_specs)} charts. Chart types: "
            f"{', '.join(chart_types) or 'none'}. "
            "Next: Judge should validate slide content.",
        )
    if prompt and not used_static_fallback:
        image_assets = {
            str(slide.get("image_query") or "").casefold(): {
                key: slide[key]
                for key in (
                    "image",
                    "image_path",
                    "image_attribution",
                    "image_credit",
                    "short_credit",
                )
                if key in slide
            }
            for slide in slides
            if isinstance(slide, dict)
            and str(slide.get("image_query") or "").strip()
            and isinstance(slide.get("image_path"), str)
            and os.path.isfile(slide["image_path"])
        }
        emit_worker_step(emit_event, req_id, "Judge", "Validating deck...")
        draft = content

        def _judge_retry() -> Any:
            return judge_and_retry_content(
                content,
                template,
                query,
                rag_context,
                judge_model,
                prompt,
                context_messages,
                supervisor,
                finalize_chart,
                session_id,
            )

        content = with_timeout(
            _judge_retry,
            STAGE_TIMEOUTS["judge_validation"],
            fallback=draft,
        )
        if content is not draft:
            content = force_hero_blocks(
                content,
                str(query),
                int(get_overall_tier()["capabilities"]["max_hero_images"]),
            )
            validate_query_location(content, target_location)
            def _fill_hero_bodies_retry() -> None:
                _ensure_hero_bodies(
                    content, supervisor, ollama, query_language, target_location
                )

            with_timeout(
                _fill_hero_bodies_retry,
                STAGE_TIMEOUTS["supervisor_content"],
                fallback=None,
            )
            _cross_reference_plant_sources(content)
            slides = content.get("slides")
            if not isinstance(slides, list):
                slides = []
            for slide in slides:
                if not isinstance(slide, dict):
                    continue
                assets = image_assets.get(
                    str(slide.get("image_query") or "").casefold()
                )
                if assets:
                    slide.update(assets)
            reused_attributions = [
                slide["image_attribution"]
                for slide in slides
                if isinstance(slide, dict)
                and isinstance(slide.get("image_attribution"), dict)
            ]
            reused_procedural = sum(
                1
                for slide in slides
                if isinstance(slide, dict)
                and isinstance(slide.get("image_path"), str)
                and os.path.isfile(slide["image_path"])
                and not slide.get("image_attribution")
            )
            missing_images = sum(
                1
                for slide in slides
                if isinstance(slide, dict)
                and slide.get("block") in IMAGE_BLOCKS
                and str(slide.get("image_query") or "").strip()
                and not (
                    isinstance(slide.get("image"), str)
                    and os.path.isfile(slide["image"])
                )
            )
            if missing_images:
                emit_worker_step(
                    emit_event,
                    req_id,
                    "Scout",
                    f"Fetching {missing_images} image"
                    f"{'s' if missing_images > 1 else ''}...",
                )
            def _fetch_extra_images() -> tuple[list[dict[str, Any]], int]:
                return _attach_slide_images(
                    content,
                    resolved_template,
                    destination,
                    log,
                    target_location,
                    supervisor,
                    ollama,
                    emit_event,
                    req_id,
                    interactive,
                )

            extra_attributions, extra_procedural = with_timeout(
                _fetch_extra_images,
                STAGE_TIMEOUTS["wikimedia_fetch"] * 3,
                fallback=([], 0),
            )
            attributions = [*reused_attributions, *extra_attributions]
            procedural = reused_procedural + extra_procedural
            _merge_image_credits(content, attributions, procedural)
    ensure_outline(content, template, str(query), query_language, log)
    ensure_plant_heading(content, query_language)
    slides = content.get("slides")
    if not isinstance(slides, list):
        slides = []
    plant_data = _verified_plant_data(slides)
    emit_worker_step(
        emit_event, req_id, "Supervisor", "Assembling PPTX file..."
    )
    path = generate_pptx(
        resolved_template,
        content,
        resolved_template,
        destination,
        rag_context=rag_context,
        user_name=identity["user_name"],
        current_date=identity["current_date"],
        block_sequence=block_plan,
        plant_data=plant_data,
    )
    if session_id:
        file_size_kb = round(os.path.getsize(path) / 1024)
        write_scratchpad(
            session_id,
            "supervisor",
            f"File assembled at {path}. Total slides: {len(slides)}. "
            f"Size: {file_size_kb} KB.",
        )
    emit_worker_step(emit_event, req_id, "Supervisor", "Deck ready.")
    log(f"Step 5/5: Complete. Total time: {time.monotonic() - total_start:.1f}s")
    return {"success": True, "file_path": path, "template_id": template["id"]}
