"""Shared definitions for PDF and Word memo layouts."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MemoTemplate:
    label: str
    title_size: float
    body_size: float
    section_size: float
    citation_size: float
    section_order: tuple[str, ...]
    include_plants: bool
    include_law: bool
    include_site: bool
    checklist: bool = False
    prompt_instruction: str = ""
    # Presentation profile shared by the PDF and Word renderers. Each named
    # template owns a distinct block sequence and visual treatment; `visual`
    # selects the cover/banner style, `show_conversation` decides whether the
    # chat transcript is part of the document at all, and `front_sections`
    # lists memo sections that render before the transcript.
    visual: str = "memo"
    cover_page: bool = False
    show_conversation: bool = True
    front_sections: tuple[str, ...] = ()


MEMO_TEMPLATES: dict[str, MemoTemplate] = {
    "default": MemoTemplate(
        "Default Memo", 25, 9.5, 12, 9.5,
        ("Legal Constraints", "Plant Palette", "Site Context"),
        True, True, True,
        visual="memo",
        cover_page=True,
    ),
    "client_summary": MemoTemplate(
        "Client Summary", 21, 10.5, 11, 9.5,
        ("Recommendations", "Site Context", "Plant Palette"),
        True, False, True,
        prompt_instruction=(
            "Write in plain language for a client. Avoid legal jargon and focus "
            "on clear recommendations, using site and plant details when present."
        ),
        visual="client",
        front_sections=("Recommendations",),
    ),
    "legal_reference": MemoTemplate(
        "Legal Reference", 24, 10, 14, 12.5,
        ("Legal Constraints",),
        False, True, False,
        prompt_instruction=(
            "Focus on laws, articles, and prominent citations found in the "
            "conversation. Do not include plant or site sections, and do not "
            "invent legal authorities or citations."
        ),
        visual="legal",
        show_conversation=False,
        front_sections=("Legal Constraints",),
    ),
    "checklist": MemoTemplate(
        "Checklist", 22, 10, 12, 10.5,
        ("Checklist", "Legal Constraints"),
        False, True, False,
        checklist=True,
        prompt_instruction=(
            "Do not invent filing requirements."
        ),
        visual="checklist",
        show_conversation=False,
        front_sections=("Checklist", "Legal Constraints"),
    ),
    "site_analysis": MemoTemplate(
        "Site Analysis", 23, 10, 13, 10,
        ("Site Context", "Plant Palette"),
        True, False, True,
        prompt_instruction=(
            "Describe the site from the supplied map, coordinates, and site "
            "notes, then suggest plants from the verified plant table. Never "
            "invent coordinates, measurements, or site details."
        ),
        visual="site",
        show_conversation=False,
        front_sections=("Site Context", "Plant Palette"),
    ),
}

# Registry template IDs map onto the shared memo layout keys so a caller may
# pass either form without knowing which registry produced the request.
TEMPLATE_ALIASES: dict[str, str] = {
    "default_memo": "default",
    "pdf_default_memo": "default",
    "docx_default_memo": "default",
    "pdf_client_summary": "client_summary",
    "docx_client_summary": "client_summary",
    "pdf_legal_reference": "legal_reference",
    "docx_legal_reference": "legal_reference",
    "pdf_checklist": "checklist",
    "docx_checklist": "checklist",
    "pdf_site_analysis": "site_analysis",
    "pdf_site_analysis_report": "site_analysis",
    "docx_site_analysis": "site_analysis",
    "docx_site_analysis_report": "site_analysis",
}

_INTENTS = (
    ("checklist", re.compile(
        r"\bchecklist\b|\bsteps?\b|what\s+do\s+i\s+need\s+to\s+file",
        re.IGNORECASE,
    )),
    ("site_analysis", re.compile(
        r"\bsite\s+analysis\b|\bsite\s+report\b|\banaly[sz]e\s+(?:the\s+)?site\b",
        re.IGNORECASE,
    )),
    ("client_summary", re.compile(r"\bclient\b", re.IGNORECASE)),
    ("legal_reference", re.compile(r"\b(?:legal|laws?|articles?)\b", re.IGNORECASE)),
)


def get_template_type(template_type: str | None = None) -> str:
    """Validate a template key; omitted keys retain the legacy default."""
    selected = "default" if template_type is None else template_type
    if not isinstance(selected, str):
        raise TypeError("The memo template must be a string.")
    selected = TEMPLATE_ALIASES.get(selected, selected)
    if selected not in MEMO_TEMPLATES:
        raise ValueError(f"Unknown memo template: {template_type}")
    return selected


def resolve_template_type(prompt: str, explicit: str | None = None) -> str:
    """Use an explicit selection when present, otherwise infer from the prompt."""
    if explicit is not None:
        return get_template_type(explicit)
    for template_type, pattern in _INTENTS:
        if pattern.search(prompt):
            return template_type
    return "default"


def format_template_markdown(markdown: str, template_type: str) -> str:
    """Normalize generated checklist content while preserving its sections."""
    if not MEMO_TEMPLATES[template_type].checklist:
        return markdown
    lines = markdown.splitlines()
    first_content = next(
        (index for index, line in enumerate(lines) if line.strip()),
        None,
    )
    formatted: list[str] = []
    seen_items: set[str] = set()
    current_section = ""
    section_headings = {
        "summary",
        "checklist",
        "legal constraints",
        "site context",
    }
    for index, line in enumerate(lines):
        if not line.strip():
            formatted.append(line)
            continue
        if line.lstrip().startswith("#"):
            heading = re.sub(r"^\s*#+\s*", "", line).strip().rstrip(":")
            if heading.casefold() in section_headings:
                current_section = heading.casefold()
            formatted.append(line)
            continue
        heading = re.sub(
            r"^\s*(?:\[\s*\d+[.)]\s*\]?\s*|\d+[.)]\s*)",
            "",
            line,
        ).strip().strip("*_# \t:").rstrip(":")
        if heading.casefold() in section_headings:
            current_section = heading.casefold()
            formatted.append(f"## {heading}")
            continue
        if re.match(r"^\s*\*\*[^*\n].*(?:\*\*)?\s*$", line):
            heading = line.strip().strip("*_# \t:").rstrip(":")
            if heading.casefold() in section_headings:
                current_section = heading.casefold()
            formatted.append(line)
            continue
        if current_section in {"summary", "legal constraints", "site context"}:
            formatted.append(line)
            continue
        is_list_item = re.match(
            r"^\s*(?:[-*+]\s*|\[?\d+[.)]\s*|\[\s*[xX]?\s*\]\s*)",
            line,
        )
        next_nonempty = next(
            (item for item in lines[index + 1 :] if item.strip()),
            "",
        )
        if (
            not is_list_item
            and (
                index == first_content and re.match(r"^\s*[-*+\d]", next_nonempty)
                or line.rstrip().endswith(":")
            )
        ):
            formatted.append(line)
            continue
        is_checked = bool(
            re.match(r"^\s*(?:[-*+]\s*)?\[\s*[xX]\s*\]", line)
        )
        item = re.sub(
            r"^\s*(?:(?:[-*+]\s*)|(?:\[\s*\d+[.)]\s*\]?\s*)|(?:\d+[.)]\s*)|(?:\[\s*[xX]?\s*\]\s*))+",
            "",
            line,
        )
        item = re.sub(
            r"^\s*(?:\[\s*(?:\[\s*)?[xX]?\s*\]\s*\]?\s*)+",
            "",
            item,
        )
        normalized_item = " ".join(item.split()).casefold()
        if not normalized_item or normalized_item in seen_items:
            continue
        seen_items.add(normalized_item)
        formatted.append(f"- [{'x' if is_checked else ' '}] {item}")
    return "\n".join(formatted)


def trailing_sections(template_type: str) -> tuple[str, ...]:
    """Return section headings that render after the transcript block."""
    template = MEMO_TEMPLATES[get_template_type(template_type)]
    return tuple(
        name for name in template.section_order if name not in template.front_sections
    )


def messages_for_template(
    messages: list[dict[str, Any]], template_type: str
) -> list[dict[str, Any]]:
    """Remove structured memo data that a selected layout must not expose."""
    template = MEMO_TEMPLATES[get_template_type(template_type)]
    if template.include_plants and template.include_law and template.include_site:
        return messages
    filtered: list[dict[str, Any]] = []
    for message in messages:
        item = dict(message)
        if not template.include_plants:
            item["plant_data"] = []
        if not template.include_law:
            item["sources"] = []
        if not template.include_site:
            item["site_data"] = None
        filtered.append(item)
    return filtered
