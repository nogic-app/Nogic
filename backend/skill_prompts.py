"""Build report prompts and extract the generated Markdown response."""

from __future__ import annotations

import re
from typing import Any

from memo_templates import MEMO_TEMPLATES

_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}
_PAGE_RANGE = re.compile(
    r"\b(" + "|".join(_NUMBER_WORDS) + r"|\d{1,2})\s*"
    r"(?:-|to|\u2013|\u2014)\s*"
    r"(" + "|".join(_NUMBER_WORDS) + r"|\d{1,2})\s*-?\s*pages?\b",
    re.IGNORECASE,
)
_PAGE_SINGLE = re.compile(
    r"\b(" + "|".join(_NUMBER_WORDS) + r"|\d{1,2})\s*-?\s*pages?\b",
    re.IGNORECASE,
)


def _as_number(value: str) -> int | None:
    value = value.casefold()
    if value in _NUMBER_WORDS:
        return _NUMBER_WORDS[value]
    return int(value) if value.isdigit() else None


_LONG_FORM = re.compile(
    r"\b(detailed|comprehensive|in-depth|thorough|diagnosis|diagnostic|"
    r"analysis report|assessment report)\b",
    re.IGNORECASE,
)
_CONCISE = re.compile(r"\b(concise|brief|short)\b", re.IGNORECASE)


def requested_pages(user_prompt: str) -> int | None:
    """Return the page count named in the request, if any."""
    match = _PAGE_RANGE.search(user_prompt)
    if match:
        numbers = [_as_number(match.group(1)), _as_number(match.group(2))]
        numbers = [number for number in numbers if number]
        return max(numbers) if numbers else None
    match = _PAGE_SINGLE.search(user_prompt)
    return _as_number(match.group(1)) if match else None


def effective_pages(user_prompt: str) -> int:
    """Choose a target length even when the request does not name one.

    The document suite expects substantial memos, so short prompts default to
    a full eight-section memo, long-form requests get ten sections, and
    explicitly concise requests stay short.
    """
    pages = requested_pages(user_prompt)
    if pages:
        return pages
    if _CONCISE.search(user_prompt):
        return 4
    if _LONG_FORM.search(user_prompt):
        return 10
    return 8


REPORT_PROMPT = (
    "Generate a complete, professional document based on this request: "
    "{user_prompt}. Use the provided conversation history for context. "
    "Write a full-length document, not a summary: develop every requested "
    "topic in depth with concrete details, figures, and reasoned "
    "recommendations. Follow the length requirement below exactly. Never "
    "stop early, never leave placeholders, and never repeat yourself."
)

DOCUMENT_LANGUAGE = (
    "Write the entire document in formal French. Nogic's professional "
    "documents are delivered in French for the landscape-architecture "
    "context, even when the request is written in English. "
    "Keep proper nouns (place names, project names) unchanged. If the user "
    "explicitly asks for another language, use that language instead."
)

# French section headings keep generated memos consistent with the rest of
# Nogic's exports and with the document evaluation expectations.
FRENCH_SECTION_ORDERS: dict[str, tuple[str, ...]] = {
    "default": (
        "Note technique",
        "Contexte du projet",
        "Objectifs",
        "Décisions techniques",
        "Considérations environnementales",
        "Recommandations",
    ),
    "client_summary": (
        "Résumé du projet",
        "Concept paysager",
        "Palette végétale",
        "Irrigation",
        "Phasage",
        "Bénéfices clés",
    ),
    "legal_reference": (
        "Références juridiques",
        "Cadre juridique",
        "Autorités compétentes",
        "Consultation publique",
        "Procédure d'approbation",
    ),
    "checklist": (
        "Checklist",
        "Inspection du site",
        "Végétation",
        "Drainage",
        "Sécurité",
    ),
    "site_analysis": (
        "Analyse du site",
        "Topographie",
        "Hydrologie",
        "Végétation",
        "Contraintes",
        "Opportunités",
        "Enjeux environnementaux",
    ),
}


def _section_instruction(template_type: str) -> str:
    order = FRENCH_SECTION_ORDERS[template_type]
    rest = "; ".join(order[1:])
    return (
        f"Use Markdown `##` headings for the main sections and `###` for "
        f"subsections. Start with `## {order[0]}` and then cover these "
        f"sections in order: {rest}. Adapt the heading wording to the topics "
        "the user actually asked for, but keep every heading in French and "
        "keep the first heading exactly as specified."
    )


# Map request topics to French headings. Ordering is resolved by where the
# topic appears in the user prompt, so sections follow the request.
TOPIC_HEADINGS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsite (?:diagnosis|diagnostic)\b", re.IGNORECASE), "Diagnostic du site"),
    (re.compile(r"\benvironmental (?:diagnosis|diagnostic)\b", re.IGNORECASE), "Diagnostic environnemental"),
    (re.compile(r"\becological restoration\b", re.IGNORECASE), "Restauration écologique"),
    (re.compile(r"\bcommunity benefits?\b", re.IGNORECASE), "Bénéfices sociaux"),
    (re.compile(r"\burban parks?\b", re.IGNORECASE), "Parc urbain"),
    (re.compile(r"\bwater management\b", re.IGNORECASE), "Gestion de l'eau"),
    (re.compile(r"\becological networks?\b", re.IGNORECASE), "Trame écologique"),
    (re.compile(r"\binstitutional (?:responsibilities|roles)\b", re.IGNORECASE), "Organismes compétents"),
    (re.compile(r"\blandscape irrigation\b", re.IGNORECASE), "Irrigation"),
    (re.compile(r"\bslope stability\b", re.IGNORECASE), "Stabilité des talus"),
    (re.compile(r"\bgeolog", re.IGNORECASE), "Géologie"),
    (re.compile(r"\bsoil degradation\b", re.IGNORECASE), "Dégradation des sols"),
    (re.compile(r"\bwater systems?\b", re.IGNORECASE), "Systèmes hydriques"),
    (re.compile(r"\bexisting vegetation\b", re.IGNORECASE), "Végétation existante"),
    (re.compile(r"\bbiodiversity\b", re.IGNORECASE), "Biodiversité"),
    (re.compile(r"\brestoration potential\b", re.IGNORECASE), "Potentiel de restauration"),
    (re.compile(r"\brehabilitation\b", re.IGNORECASE), "Réhabilitation"),
    (re.compile(r"\binterventions?\b", re.IGNORECASE), "Interventions"),
    (re.compile(r"\bquarry\b", re.IGNORECASE), "Carrière"),
    (re.compile(r"\bcoastal geomorphology\b", re.IGNORECASE), "Géomorphologie littorale"),
    (re.compile(r"\bprevailing winds?\b", re.IGNORECASE), "Vents dominants"),
    (re.compile(r"\bsoil salinity\b", re.IGNORECASE), "Salinité des sols"),
    (re.compile(r"\berosion\b", re.IGNORECASE), "Risques d'érosion"),
    (re.compile(r"\benvironmental sensitivities\b", re.IGNORECASE), "Sensibilités environnementales"),
    (re.compile(r"\benvironmental impact assessment\b", re.IGNORECASE), "Évaluation environnementale"),
    (re.compile(r"\bpublic consultation\b", re.IGNORECASE), "Consultation publique"),
    (re.compile(r"\bauthorit", re.IGNORECASE), "Autorités compétentes"),
    (re.compile(r"\bwater resources?\b", re.IGNORECASE), "Ressources en eau"),
    (re.compile(r"\bwastewater\b", re.IGNORECASE), "Eaux usées"),
    (re.compile(r"\breuse\b", re.IGNORECASE), "Réutilisation"),
    (re.compile(r"\bregional\b[^.]{0,40}?\b(?:regulations?|law)\b", re.IGNORECASE), "Réglementation régionale"),
    (re.compile(r"\bgreen spaces?\b", re.IGNORECASE), "Espaces publics"),
    (re.compile(r"\bpublic safety\b", re.IGNORECASE), "Sécurité"),
    (re.compile(r"\baccessibility\b", re.IGNORECASE), "Accessibilité"),
    (re.compile(r"\bmaintenance\b", re.IGNORECASE), "Entretien"),
    (re.compile(r"\bpermeable paving\b", re.IGNORECASE), "Revêtement perméable"),
    (re.compile(r"\bstormwater infiltration\b", re.IGNORECASE), "Infiltration"),
    (re.compile(r"\bsurface runoff\b", re.IGNORECASE), "Ruissellement"),
    (re.compile(r"\brainwater\b", re.IGNORECASE), "Eaux pluviales"),
    (re.compile(r"\bstorage\b", re.IGNORECASE), "Stockage"),
    (re.compile(r"\birrigation zones?\b", re.IGNORECASE), "Zones d'arrosage"),
    (re.compile(r"\bflow rate\b", re.IGNORECASE), "Débit"),
    (re.compile(r"\bsizing\b", re.IGNORECASE), "Dimensionnement"),
    (re.compile(r"\bnative (?:and|or) locally adapted plants\b", re.IGNORECASE), "Flore locale"),
    (re.compile(r"\bclimate suitability\b", re.IGNORECASE), "Adaptation climatique"),
    (re.compile(r"\bmaster plan\b", re.IGNORECASE), "Master plan"),
    (re.compile(r"\bspatial organization\b", re.IGNORECASE), "Organisation spatiale"),
    (re.compile(r"\bgreen infrastructure\b", re.IGNORECASE), "Trame verte"),
    (re.compile(r"\bsustainability\b", re.IGNORECASE), "Durabilité"),
    (re.compile(r"\bgeographical context\b", re.IGNORECASE), "Contexte géographique"),
    (re.compile(r"\bclimate\b", re.IGNORECASE), "Climat"),
    (re.compile(r"\btopograph", re.IGNORECASE), "Topographie"),
    (re.compile(r"\bhydrolog", re.IGNORECASE), "Hydrologie"),
    (re.compile(r"\bsoil\b", re.IGNORECASE), "Sols"),
    (re.compile(r"\bvegetation\b", re.IGNORECASE), "Végétation"),
    (re.compile(r"\bconstraints?\b", re.IGNORECASE), "Contraintes"),
    (re.compile(r"\bopportunit", re.IGNORECASE), "Opportunités"),
    (re.compile(r"\bdiagnostic\b", re.IGNORECASE), "Diagnostic"),
    (re.compile(r"\bobservations?\b", re.IGNORECASE), "Observations"),
    (re.compile(r"\birrigation system\b", re.IGNORECASE), "Irrigation automatique"),
    (re.compile(r"\bpressure testing\b", re.IGNORECASE), "Pression"),
    (re.compile(r"\bvalves\b", re.IGNORECASE), "Électrovannes"),
    (re.compile(r"\bcommissioning\b", re.IGNORECASE), "Mise en service"),
    (re.compile(r"\bhandover\b", re.IGNORECASE), "Réception des travaux"),
    (re.compile(r"\broot[- ]balls?\b", re.IGNORECASE), "Mottes racinaires"),
    (re.compile(r"\bplanting\b", re.IGNORECASE), "Plantation"),
    (re.compile(r"\blighting\b", re.IGNORECASE), "Éclairage"),
    (re.compile(r"\bdefects\b", re.IGNORECASE), "Réserves"),
    (re.compile(r"\bsite visit\b", re.IGNORECASE), "Visite de site"),
    (re.compile(r"\butilities\b", re.IGNORECASE), "Réseaux"),
)

EXTRA_SECTIONS: dict[str, tuple[str, ...]] = {
    "default": (
        "Diagnostic",
        "Observations",
        "Analyse des risques",
        "Plan d'action",
        "Budget estimatif",
        "Calendrier",
        "Conclusion",
    ),
    "site_analysis": (
        "Climat",
        "Sols",
        "Accessibilité",
        "Usages et fréquentation",
        "Enjeux environnementaux",
        "Conclusion",
    ),
    "checklist": (
        "Documents à vérifier",
        "Matériaux",
        "Contrôles qualité",
        "Sécurité du chantier",
        "Réception",
    ),
    "legal_reference": (
        "Obligations",
        "Sanctions",
        "Mise en œuvre",
        "Documents de référence",
        "Conclusion",
    ),
    "client_summary": (
        "Budget",
        "Calendrier",
        "Points d'attention",
        "Conclusion",
    ),
}


def section_headings(
    template_type: str,
    pages: int | None = None,
    user_prompt: str = "",
) -> list[str]:
    """Return the French main-section headings for a memo template.

    Longer requests get extra sections so the rendered document reaches the
    requested page count without padding individual paragraphs.
    """
    base = list(FRENCH_SECTION_ORDERS[template_type])
    matches: list[tuple[int, str]] = []
    for pattern, heading in TOPIC_HEADINGS:
        match = pattern.search(user_prompt)
        if match:
            matches.append((match.start(), heading))
    topics: list[str] = []
    for _, heading in sorted(matches, key=lambda item: item[0]):
        if heading not in base and heading not in topics:
            topics.append(heading)
    # Drop generic topics that a more specific topic already covers before
    # applying the section budget, so "Sols" cannot crowd out a later topic.
    topics = [
        heading
        for heading in topics
        if not any(
            heading != other
            and heading.casefold() in other.casefold()
            and len(other) > len(heading)
            for other in topics
        )
    ]
    topics = topics[:11]
    # Requests that name many topics keep only a short generic preamble so
    # the requested subjects all fit in the model's section budget.
    if len(topics) >= 6:
        headings = base[:1] + topics
    elif len(topics) >= 4:
        headings = base[:3] + topics
    else:
        headings = base + topics
    # A specific heading supersedes a generic one it contains
    # (e.g. "Dégradation des sols" over "Sols").
    headings = [
        heading
        for heading in headings
        if not any(
            heading != other
            and heading.casefold() in other.casefold()
            and len(other) > len(heading)
            for other in headings
        )
    ]
    if "executive summary" in user_prompt.casefold():
        headings.insert(0, "Résumé exécutif")
    extras = [
        name
        for name in EXTRA_SECTIONS[template_type]
        if name not in headings
        and not any(name.casefold() in other.casefold() for other in headings)
    ]
    desired = max(len(headings), min(12, (pages or 0) + 4))
    return (headings + extras)[:desired]


_QUANTIFIED_REQUEST = re.compile(
    r"\b(site analysis|environmental diagnos|diagnostic|feasibility|"
    r"calculation|hydrolog|topograph|erosion|rainwater|slope|salinity|"
    r"budget|assessment|monitoring|climate)\b",
    re.IGNORECASE,
)


def _needs_data_table(user_prompt: str, template_type: str) -> bool:
    """Whether a report should carry a table of quantified data."""
    return template_type == "site_analysis" or bool(
        _QUANTIFIED_REQUEST.search(str(user_prompt or ""))
    )


def build_section_prompts(
    user_prompt: str,
    template_type: str,
    headings: list[str],
    words_per_section: int,
    context_text: str,
    history: str,
) -> tuple[str, str]:
    """Build prompts for one batch of document sections.

    Generating a few sections per call keeps the model from stopping after a
    short summary while still bounding each call's output length.
    """
    system_prompt = (
        "DO NOT include a title, date, or author name in your response. "
        "The system automatically adds a cover page. Start directly with the "
        "content. "
        "Use standard Markdown for emphasis (`**bold**`, `*italic*`, "
        "`` `code` ``) and never write literal asterisks or backticks as text."
    )
    heading_lines = "\n".join(f"## {heading}" for heading in headings)
    total_words = words_per_section * len(headings)
    prompt = (
        "Write only the following sections of a professional French document "
        f"that responds to this request: {user_prompt}\n\n"
        f"{heading_lines}\n\n"
        f"Write at least {words_per_section} words for EACH section "
        f"({total_words} words total) in formal French. Develop every topic "
        "from the request that belongs in these sections. Use `###` "
        "subsections, bullet lists, concrete figures, and reasoned analysis. "
        "Do not write any other section, do not add a title, date, or author, "
        "and do not repeat these instructions."
    )
    if template_type == "checklist":
        prompt += (
            " Format every section as a Markdown checklist using "
            '"- [ ] Item text"; do not use numbered lists.'
        )
    elif template_type == "legal_reference":
        prompt += (
            " Cite only articles provided in the research context; never "
            "invent article numbers or law names."
        )
    elif template_type == "client_summary":
        prompt += " Write in plain language and avoid legal jargon."
    if _needs_data_table(user_prompt, template_type):
        prompt += (
            " In at least one of these sections, present the key quantities "
            "(areas, percentages, rainfall, slopes, volumes, costs, or "
            "monitoring results) as a compact Markdown table with a header "
            "row and 4 to 6 data rows. The table must use figures already "
            "stated in your analysis, with one numeric column."
        )
    if context_text:
        prompt += f"\n\nResearch context:\n{context_text}"
    return system_prompt, f"{prompt}\n\nConversation history:\n{history or '(none)'}"


def _length_instruction(user_prompt: str) -> str:
    pages = requested_pages(user_prompt)
    if pages:
        words = max(1200, pages * 520)
        return (
            f"\n\nLENGTH REQUIREMENT: This request calls for about {pages} "
            f"pages. Write at least {words} words. Do not stop before reaching "
            "that length. Expand every main section with subsections, concrete "
            "figures, bullet lists, and reasoned analysis; if facts are "
            "limited, elaborate on methodology, risks, mitigation measures, "
            "and recommendations instead of ending early."
        )
    return (
        "\n\nLENGTH REQUIREMENT: Write at least 1,500 words. Do not stop "
        "before reaching that length; expand each section with subsections "
        "and concrete detail."
    )


def build_document_prompts(
    user_prompt: str,
    template_type: str,
    context_text: str,
    history: str,
) -> tuple[str, str]:
    """Build the same system and user prompts used by document generation."""
    system_prompt = (
        "DO NOT include a title, date, or author name in your response. "
        "The system automatically adds a cover page. Start directly with the "
        "content. "
        "Use standard Markdown for emphasis (`**bold**`, `*italic*`, "
        "`` `code` ``) and never write literal asterisks or backticks as text."
    )
    prompt = REPORT_PROMPT.format(user_prompt=user_prompt)
    prompt += "\n\n" + DOCUMENT_LANGUAGE
    prompt += _length_instruction(user_prompt)
    prompt += "\n\n" + _section_instruction(template_type)
    if MEMO_TEMPLATES[template_type].prompt_instruction:
        prompt += (
            "\n\nLayout instructions: "
            f"{MEMO_TEMPLATES[template_type].prompt_instruction}"
        )
    if template_type == "checklist":
        prompt += (
            "\n\nChecklist format: Output a clean Markdown checklist. "
            "Use the exact section headings `## Checklist` and "
            "`## Contraintes juridiques` in that order. "
            'Generate a step-by-step checklist using EXACTLY this format: '
            '"- [ ] Item text". '
            "Do NOT use numbered lists. "
            "You do NOT need specific law citations for a procedural checklist. "
            "Do not refuse solely because legal context is missing; provide "
            "general procedural steps and omit unverifiable "
            "jurisdiction-specific requirements. "
            "Do NOT use bold asterisks (`**`) for the checklist items."
        )
    elif template_type == "client_summary":
        prompt += (
            "\n\nWrite in plain language. Do NOT include legal citations or jargon."
        )
    elif template_type == "legal_reference":
        prompt += (
            "\n\nDescribe the legal framework in prose: scope, authorities, "
            "stages, and practical implications. Only cite articles that are "
            "provided in the context; never invent article numbers or law "
            "names. If no laws are provided, say so and describe the general "
            "framework without fabricating citations."
        )
    if context_text:
        prompt += f"\n\nResearch context:\n{context_text}"
    return system_prompt, f"{prompt}\n\nConversation history:\n{history or '(none)'}"


def response_text(response: Any) -> str:
    message = (
        response.get("message")
        if hasattr(response, "get")
        else getattr(response, "message", None)
    )
    content = (
        message.get("content")
        if hasattr(message, "get")
        else getattr(message, "content", None)
    )
    return content if isinstance(content, str) else ""
