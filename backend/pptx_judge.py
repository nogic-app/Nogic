"""Judge generated decks and validate source credits."""

from __future__ import annotations

import json
import sys
from typing import Any
from urllib.parse import urlsplit

import ollama

from pptx_content_parser import _content_from_response
from pptx_primitives import strings


def _log(message: str) -> None:
    print(f"[PPTX] {message}", file=sys.stderr)


JUDGE_MODEL_DEFAULT = "qwen3:4b"


def _deck_has_content(content: dict[str, Any]) -> bool:
    """Whether a rewritten deck carries readable slides instead of blanks.

    A Judge retry occasionally returns a list of empty objects. Replacing a
    valid draft with that would ship six blank slides, so the draft is kept.
    """
    slides = content.get("slides")
    if not isinstance(slides, list) or len(slides) < 2:
        return False
    usable = 0
    for slide in slides:
        if not isinstance(slide, dict):
            continue
        if str(slide.get("heading") or slide.get("subheading") or "").strip():
            usable += 1
            continue
        if any(
            isinstance(value, str) and value.strip()
            for key, value in slide.items()
            if key != "block"
        ):
            usable += 1
    return usable >= max(2, len(slides) // 2)


def _ensure_credits_slide(content: dict[str, Any], template: dict[str, Any]) -> None:
    """Guarantee a trailing credits slide when the template offers one.

    Its sources are validated against the RAG context at render time, so an
    empty or missing credits slide degrades to the built-in attribution
    instead of shipping a deck with no sources at all.
    """
    if "credits_sources" not in template.get("blocks", []):
        return
    slides = content.get("slides")
    if not isinstance(slides, list):
        return
    if any(
        isinstance(slide, dict) and slide.get("block") == "credits_sources"
        for slide in slides
    ):
        return
    slides.append({"block": "credits_sources", "heading": "Credits / Sources"})
    print(
        "[PPTX] Added missing credits slide (template offers credits_sources).",
        file=sys.stderr,
    )


def _judge_issues(
    content: dict[str, Any],
    template: dict[str, Any],
    query: str,
    rag_context: str | None,
    judge_model: str,
    session_id: str | None = None,
) -> list[str]:
    """Ask the Judge to validate final deck content; return its issue list.

    An empty list means the Judge passed the content. If the Judge cannot be
    reached or replies unparseably, generation is not blocked: an empty issue
    list is returned and the failure is logged.
    """
    allowed_blocks = ", ".join(template.get("blocks", []))
    prompt = f"""You are a strict presentation QA judge.
Validate the slide deck JSON below against the user request and the research
context. Return ONLY JSON: {{"valid": true, "issues": []}} or
{{"valid": false, "issues": ["specific problem", ...]}}

User request: {query}
Allowed blocks: {allowed_blocks}

Checks — report an issue when any fails:
1. The LAST slide is the credits slide when the template offers
   "credits_sources", and every credited source appears in the research context
   (no invented universities, studies, authors, or domains).
2. Every content slide carries at least one specific plant name (e.g.
   Rosmarinus officinalis) in its main text fields.
3. Every content slide carries at least one specific metric or dimension
   (number + unit) in its main text fields.
4. A "plant_card_grid" slide includes at least two plants, each with
   latin_name, water_need, and sun_exposure, and carries no chart_spec.
5. At least one slide has a renderable chart_spec (type in bar/line/pie/
   scatter/area, 2+ labels, finite numeric values) when measurable data exists.
6. No invented facts: claims must trace to the research context.

Deck JSON:
{json.dumps(content, ensure_ascii=False)}

Research context:
{rag_context or "(none provided)"}
"""
    if session_id:
        from worker_context import build_scratchpad_prompt

        scratchpad = build_scratchpad_prompt(session_id, "Judge")
        if scratchpad:
            prompt = f"{scratchpad}\n\n{prompt}"
    try:
        response = ollama.chat(
            model=judge_model,
            messages=[{"role": "user", "content": prompt}],
            think=False,
            format="json",
            options={"num_predict": 1024, "temperature": 0.0, "num_ctx": 16384},
            stream=False,
        )
        verdict = _content_from_response(response)
    except Exception as error:  # noqa: BLE001 - judge must not block generation
        _log(f"Judge validation failed ({type(error).__name__}): {error}")
        return []
    if verdict.get("valid") is True:
        _log(f"Judge passed the content ({judge_model})")
        return []
    issues = verdict.get("issues")
    if not isinstance(issues, list) or not issues:
        issues = ["The judge flagged the content as invalid without details."]
    issue_list = [str(issue).strip() for issue in issues if str(issue).strip()]
    _log(
        f"Judge found {len(issue_list)} issue(s) ({judge_model}): "
        + "; ".join(issue_list)
    )
    return issue_list


def _validate_credits(
    slides: list[Any],
    rag_context: str | None,
    plant_data: list[dict[str, Any]] | None = None,
) -> None:
    """Drop credit sources that are absent from the RAG context (hallucinations).

    Explicit RAG URLs, plant-table URLs, and known source attributions are
    retained even when their full credit line is not verbatim in the context.
    """
    has_rag = isinstance(rag_context, str) and bool(rag_context.strip())
    rag_text = rag_context.casefold() if has_rag else ""
    plants = plant_data or []
    known_sources = ("NC State Extension", "RHS", "PFAF", "Kew")
    for item in slides:
        if not isinstance(item, dict) or item.get("block") != "credits_sources":
            continue
        for field in ("credits", "sources"):
            raw = item.get(field)
            if raw is None:
                continue
            if isinstance(raw, str):
                candidates = [raw] if raw.strip() else []
            elif isinstance(raw, list):
                candidates = strings(raw)
            else:
                candidates = []
            kept: list[str] = []
            for source in candidates:
                lowered = source.casefold()
                matches_rag = bool(rag_text and lowered in rag_text)
                matches_plant = any(
                    url.strip().casefold() in lowered
                    for plant in plants
                    for url in str(
                        plant.get("source_url") or plant.get("source") or ""
                    ).split("|")
                    if url.strip()
                )
                matches_known = any(name.casefold() in lowered for name in known_sources)
                if has_rag and not (
                    matches_rag or matches_plant or matches_known
                ):
                    print(
                        f"[PPTX-DIAG] Rejected credit: {source}",
                        file=sys.stderr,
                        flush=True,
                    )
                else:
                    kept.append(source)
            item[field] = kept
        if not strings(item.get("credits")) and strings(item.get("sources")):
            item["credits"] = strings(item["sources"])
        if not strings(item.get("credits")):
            item["credits"] = ["Generated by Nogic from user prompt."]
        credits = strings(item.get("credits"))
        if len(credits) <= 1 and plants:
            added = []
            for plant in plants:
                source_url = str(
                    plant.get("source_url") or plant.get("source") or ""
                ).strip()
                if not source_url:
                    continue
                source_name = str(plant.get("source_name") or "").strip()
                if not source_name:
                    lowered_url = source_url.casefold()
                    source_name = next(
                        (
                            name
                            for name, domain in (
                                ("NC State Extension", "ncsu.edu"),
                                ("RHS", "rhs.org.uk"),
                                ("PFAF", "pfaf.org"),
                                ("Kew", "kew.org"),
                            )
                            if domain in lowered_url
                        ),
                        "Source",
                    )
                for url in source_url.split("|"):
                    url = url.strip()
                    parsed_url = urlsplit(url)
                    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
                        continue
                    credit = f"{source_name}: {url}"
                    if url and credit not in credits and credit not in added:
                        added.append(credit)
            if added:
                if not credits or credits == ["Generated by Nogic from user prompt."]:
                    credits = []
                item["credits"] = [*credits, *added]


def judge_and_retry_content(
    content: dict[str, Any],
    template: dict[str, Any],
    query: str,
    rag_context: str | None,
    judge_model: str,
    prompt: str,
    context_messages: list[dict[str, Any]],
    supervisor: str,
    finalize: Any,
    session_id: str | None = None,
) -> dict[str, Any]:
    """Judge a draft and make at most one retry without losing readable content."""
    issues = _judge_issues(
        content, template, query, rag_context, judge_model, session_id
    )
    if session_id:
        from worker_context import write_scratchpad

        write_scratchpad(
            session_id,
            "judge",
            f"Judge verdict: {'fail' if issues else 'pass'}. "
            f"Issues: {'; '.join(issues) if issues else 'none'}. "
            "Next: Supervisor should assemble.",
        )
    if not issues:
        return content
    retry_prompt = (
        prompt
        + "\n\nA QA judge found these problems. Fix every one of them "
        + "in your rewrite:\n"
        + "\n".join(f"- {issue}" for issue in issues)
    )
    if session_id:
        from worker_context import build_scratchpad_prompt

        scratchpad = build_scratchpad_prompt(session_id, "Supervisor")
        if scratchpad:
            retry_prompt = f"{scratchpad}\n\n{retry_prompt}"
    messages = [
        {"role": "system", "content": retry_prompt},
        *context_messages,
        {"role": "user", "content": query},
    ]
    _log("Retrying content generation with judge feedback (1/1).")
    response = ollama.chat(
        model=supervisor,
        messages=messages,
        think=False,
        format="json",
        options={"num_predict": 4096, "temperature": 0.1, "num_ctx": 16384},
        stream=False,
    )
    try:
        rewritten = _content_from_response(response)
    except (ValueError, TypeError, json.JSONDecodeError) as error:
        _log(
            f"Judge retry returned unparseable content "
            f"({type(error).__name__}: {error}); keeping the original draft."
        )
        return content
    if not _deck_has_content(rewritten):
        _log("Judge retry returned an empty deck; keeping the original draft.")
        return content
    finalize(rewritten)
    return rewritten

