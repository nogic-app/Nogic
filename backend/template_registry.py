"""Load and select document templates from the shared JSON registries."""

from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

GENERIC_KEYWORDS = (
    "presentation", "deck", "slides", "memo", "document",
    "report", "analysis", "summary", "overview", "brief",
)

if getattr(sys, "frozen", False):
    TEMPLATE_DIR = Path(sys._MEIPASS) / "data" / "templates"
else:
    TEMPLATE_DIR = (
        Path(__file__).resolve().parent.parent
        / "Nogic"
        / "src"
        / "data"
        / "templates"
    )


def _read_json(filename: str) -> Any:
    path = TEMPLATE_DIR / filename
    with path.open(encoding="utf-8") as template_file:
        return json.load(template_file)


def _normalize(text: str) -> str:
    return re.sub(r"[^\w]+", " ", text.casefold()).strip()


def select_template(query: str, format: str) -> dict[str, Any]:
    """Choose the closest registered template for a request and output format."""
    if not isinstance(query, str):
        raise TypeError("The template query must be a string.")
    if not isinstance(format, str):
        raise TypeError("The template format must be a string.")
    requested_format = format.strip().casefold()
    normalized_format = {"word": "docx"}.get(
        requested_format,
        requested_format,
    )
    registry = _read_json("registry.json")
    if not isinstance(registry, dict) or normalized_format not in registry:
        raise ValueError(f"Unsupported document format: {format}")

    templates = registry[normalized_format]
    normalized_query = f" {_normalize(query)} "
    if normalized_format == "pptx":
        landscape_terms = {
            "landscape", "paysage", "city", "ville",
            "geography", "geographie", "climate", "climat",
        }
        if any(f" {_normalize(term)} " in normalized_query for term in landscape_terms):
            landscape = next(
                (
                    template
                    for template in templates
                    if template.get("id") == "pptx_landscape_local"
                ),
                None,
            )
            if landscape is not None:
                return dict(landscape)
    selected = None
    best_score = 0
    for template in templates:
        keywords = template.get("keywords", [])
        score = sum(
            1
            for keyword in keywords
            if _normalize(keyword) not in GENERIC_KEYWORDS
            if f" {_normalize(keyword)} " in normalized_query
        )
        if score > best_score:
            selected = template
            best_score = score
    if selected is None:
        selected = next(
            template
            for template in templates
            if template["id"] in {
                "pdf_default_memo",
                "docx_default_memo",
                "pptx_default_deck",
            }
        )
    return dict(selected)


def find_template(template_id: str, format: str) -> dict[str, Any] | None:
    """Return a registered template by ID for an output format, or None."""
    if not isinstance(template_id, str):
        return None
    if not isinstance(format, str):
        return None
    requested_format = format.strip().casefold()
    normalized_format = {"word": "docx"}.get(requested_format, requested_format)
    registry = _read_json("registry.json")
    if not isinstance(registry, dict):
        return None
    templates = registry.get(normalized_format)
    if not isinstance(templates, list):
        return None
    return next(
        (
            dict(template)
            for template in templates
            if template.get("id") == template_id.strip()
        ),
        None,
    )


def resolve_template_id(
    template_id: str | None,
    format: str,
) -> dict[str, Any] | None:
    """Validate an explicitly selected template ID.

    Returns the registry entry, or None when the caller should fall back to
    keyword-based auto-detection. Unknown IDs are logged, never raised, so an
    explicit selection can never break document generation.
    """
    if template_id is None:
        return None
    if not isinstance(template_id, str) or not template_id.strip():
        logger.warning(
            "[TEMPLATE] Ignoring invalid template_id %r; using auto-detect.",
            template_id,
        )
        return None
    template = find_template(template_id, format)
    if template is None:
        logger.warning(
            "[TEMPLATE] Unknown %s template id %r; using auto-detect.",
            format,
            template_id,
        )
    return template


def apply_design_token(template: dict[str, Any]) -> dict[str, Any]:
    """Attach the referenced design profile while preserving template metadata."""
    if not isinstance(template, dict):
        raise TypeError("Template metadata must be a dictionary.")
    token_id = template.get("design_token")
    if not isinstance(token_id, str) or not token_id:
        raise ValueError("Template metadata must include a design_token ID.")
    tokens = _read_json("designTokens.json")
    if not isinstance(tokens, list):
        raise TypeError("The design token registry must contain a list.")
    profile = next(
        (item for item in tokens if item.get("id") == token_id),
        None,
    )
    if profile is None:
        raise ValueError(f"Unknown design token: {token_id}")
    return {**template, "design": profile}


def get_layout_block(block_id: str) -> dict[str, Any]:
    """Return one layout-block definition from the shared JSON registry."""
    blocks = _read_json("layoutBlocks.json")
    if not isinstance(blocks, list):
        raise TypeError("The layout-block registry must contain a list.")
    block = next(
        (item for item in blocks if item.get("id") == block_id),
        None,
    )
    if block is None:
        raise ValueError(f"Unknown layout block: {block_id}")
    return dict(block)
