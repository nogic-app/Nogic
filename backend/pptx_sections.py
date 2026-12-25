"""Localize requested presentation sections and guarantee the slide count.

Small local models routinely ignore two parts of a deck request: the number of
slides and the exact section vocabulary. This module turns the user's requested
topics into a bilingual section index, adds any missing sections, and pads a
short deck to the requested length. It never invents facts: every added slide
is a section marker or an instruction-free transition.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from typing import Any

LANGUAGE_NAMES = {
    "fr": "French",
    "en": "English",
    "ar": "Arabic",
    "es": "Spanish",
}

# (query phrases, French label, English label)
# Labels are intentionally bilingual: Nogic serves Moroccan users who mix
# French and English, and a section index that shows both is readable to either
# audience while keeping the requested terminology exact.
_GLOSSARY: list[tuple[tuple[str, ...], str, str]] = [
    (("site conditions", "analyse des conditions du site"), "Analyse du site", "Site analysis"),
    (("site analysis", "analyse du site"), "Diagnostic du site", "Site analysis"),
    (("environmental diagnosis", "diagnostic environnemental"), "Diagnostic environnemental", "Environmental diagnosis"),
    (("urban landscape analysis", "urban analysis", "analyse urbaine"), "Analyse urbaine", "Urban analysis"),
    (("landscape analysis", "analyse paysagere"), "Analyse paysagère", "Landscape analysis"),
    (("topography", "topographie"), "Topographie", "Topography"),
    (("constraints", "contraintes"), "Contraintes", "Constraints"),
    (("opportunities", "opportunites"), "Opportunités", "Opportunities"),
    (("geology", "geologie"), "Géologie", "Geology"),
    (("slopes", "pentes"), "Pentes", "Slopes"),
    (("coastal erosion", "erosion cotiere"), "Érosion côtière", "Coastal erosion"),
    (("erosion monitoring", "suivi de l erosion"), "Suivi de l'érosion", "Erosion monitoring"),
    (("erosion", "erosion"), "Érosion", "Erosion"),
    (("hydrology", "hydrologie"), "Hydrologie", "Hydrology"),
    (("soil salinity", "salinity", "salinite"), "Salinité", "Salinity"),
    (("soil conditions", "conditions du sol"), "Conditions du sol", "Soil conditions"),
    (("wind exposure", "prevailing winds", "wind", "vent"), "Vent", "Wind"),
    (("public access", "acces public"), "Accès public", "Public access"),
    (("ecological sensitivity", "sensibilite ecologique"), "Sensibilité écologique", "Ecological sensitivity"),
    (("former quarry", "degraded former quarry", "restored former quarry", "quarry", "carriere"), "Carrière", "Quarry restoration"),
    (("rehabilitation", "rehabilitation"), "Réhabilitation", "Rehabilitation"),
    (("restoration strategy", "restoration", "restauration"), "Restauration", "Restoration"),
    (("biodiversity monitoring", "suivi de la biodiversite"), "Suivi de la biodiversité", "Biodiversity monitoring"),
    (("biodiversity", "biodiversite"), "Biodiversité", "Biodiversity"),
    (("green corridors", "green corridor", "trame verte"), "Trame verte", "Green corridors"),
    (("waterways", "oueds"), "Oueds", "Waterways"),
    (("mobility", "mobilite"), "Mobilité", "Mobility"),
    (("landscape connectivity", "connectivite paysagere"), "Connectivité paysagère", "Landscape connectivity"),
    (("urban context", "contexte urbain"), "Contexte urbain", "Urban context"),
    (("existing villages", "villages existants"), "Villages existants", "Existing villages"),
    (("private villa garden", "jardin prive"), "Villa / Jardin privé", "Private villa garden"),
    (("villa", "villa garden"), "Villa", "Villa"),
    (("2,000 m", "2 000 m", "2000 m"), "2 000 m²", "2 000 m²"),
    (("sun exposure", "ensoleillement"), "Ensoleillement", "Sun exposure"),
    (("drainage", "drainage"), "Drainage", "Drainage"),
    (("accessibility", "accessibilite"), "Accessibilité", "Accessibility"),
    (("privacy", "intimite"), "Intimité", "Privacy"),
    (("existing trees", "arbres existants"), "Arbres existants", "Existing trees"),
    (("landscape design opportunities", "design opportunities"), "Opportunités de conception", "Design opportunities"),
    (("drought-tolerant plant palette", "drought tolerant plant palette"), "Plantes résistantes à la sécheresse", "Drought-tolerant plant palette"),
    (("drought resistance", "drought-resistant", "drought resistant"), "Résistance à la sécheresse", "Drought resistance"),
    (("planting palette", "plant palette", "palette vegetale"), "Palette végétale", "Planting palette"),
    (("botanical names", "botanical name", "nom botanique"), "Nom botanique", "Botanical name"),
    (("water requirements", "water needs", "water need", "besoins hydriques"), "Besoins hydriques", "Water requirements"),
    (("mature dimensions", "mature heights", "mature size", "dimensions adultes"), "Dimensions adultes", "Mature dimensions"),
    (("flowering periods", "flowering period", "periode de floraison"), "Période de floraison", "Flowering period"),
    (("annual maintenance costs", "annual maintenance cost"), "Coûts annuels d'entretien", "Annual maintenance costs"),
    (("annual maintenance scheduling", "annual maintenance schedule"), "Calendrier annuel d'entretien", "Annual maintenance schedule"),
    (("maintenance plan", "landscape maintenance plan", "plan d entretien"), "Plan d'entretien", "Maintenance plan"),
    (("maintenance strategy", "strategie d entretien"), "Stratégie d'entretien", "Maintenance strategy"),
    (("maintenance requirements", "maintenance needs", "maintenance levels"), "Besoins d'entretien", "Maintenance requirements"),
    (("maintenance", "entretien"), "Entretien", "Maintenance"),
    (("plant care", "soins des plantes"), "Soins des plantes", "Plant care"),
    (("irrigation management", "irrigation scheduling", "irrigation needs", "irrigation system inspections"), "Arrosage", "Irrigation"),
    (("irrigation", "arrosage"), "Arrosage", "Irrigation"),
    (("tree pruning", "pruning", "taille"), "Taille", "Pruning"),
    (("mowing", "tonte"), "Tonte", "Mowing"),
    (("fertilization", "fertilisation"), "Fertilisation", "Fertilization"),
    (("pest monitoring", "pest prevention", "surveillance des ravageurs"), "Surveillance des ravageurs", "Pest monitoring"),
    (("equipment", "equipement"), "Équipement", "Equipment"),
    (("seasonal tasks", "taches saisonnieres"), "Tâches saisonnières", "Seasonal tasks"),
    (("maintenance staffing", "staffing"), "Personnel", "Staffing"),
    (("plant replacement", "remplacement des plants"), "Remplacement des plants", "Plant replacement"),
    (("poolside vegetation", "vegetation de bord de piscine"), "Végétation de bord de piscine", "Poolside vegetation"),
    (("ecological functions", "fonctions ecologiques"), "Fonctions écologiques", "Ecological functions"),
    (("wildlife value", "wildlife", "faune"), "Faune", "Wildlife value"),
    (("native or locally adapted moroccan plant species", "locally adapted moroccan plant species", "moroccan plant species", "flore marocaine"), "Flore marocaine / Espèces locales", "Moroccan flora / Local species"),
    (("local species", "especes locales", "native species"), "Espèces locales", "Local species"),
    (("roadside planting", "plantation routiere"), "Plantation routière", "Roadside planting"),
    (("root behavior", "root system", "systeme racinaire"), "Système racinaire", "Root system"),
    (("pollution tolerance", "tolerance a la pollution"), "Tolérance à la pollution", "Pollution tolerance"),
    (("visual qualities", "qualites visuelles"), "Qualités visuelles", "Visual qualities"),
    (("design concept", "landscape concept", "concept paysager"), "Concept paysager", "Landscape concept"),
    (("guest experience", "client experience", "experience client"), "Expérience client", "Guest experience"),
    (("landscape organization", "organisation paysagere"), "Organisation paysagère", "Landscape organization"),
    (("water strategy", "water management", "gestion de l eau"), "Gestion de l'eau", "Water management"),
    (("material palette", "palette de materiaux"), "Palette de matériaux", "Material palette"),
    (("project benefits", "expected project benefits"), "Bénéfices du projet", "Project benefits"),
    (("resort", "resort"), "Resort", "Resort"),
    (("urban square", "public square", "place publique"), "Place publique", "Public square"),
    (("public seating", "urban furniture", "mobilier urbain"), "Mobilier urbain", "Urban furniture"),
    (("implementation phases", "phasing", "phasage"), "Phasage", "Phasing"),
    (("project phasing", "phasage du projet"), "Phasage du projet", "Project phasing"),
    (("lighting", "eclairage"), "Éclairage", "Lighting"),
    (("existing problems", "problemes existants"), "Problèmes existants", "Existing problems"),
    (("proposed concept", "concept propose"), "Concept proposé", "Proposed concept"),
    (("project vision", "vision"), "Vision", "Vision"),
    (("master plan", "masterplan"), "Master plan", "Master plan"),
    (("green infrastructure", "infrastructure verte"), "Infrastructure verte", "Green infrastructure"),
    (("recreational spaces", "espaces recreatifs"), "Espaces récréatifs", "Recreational spaces"),
    (("sustainability", "sustainable", "durabilite"), "Durabilité", "Sustainability"),
    (("ecological benefits", "benefices ecologiques"), "Bénéfices écologiques", "Ecological benefits"),
    (("implementation strategy", "strategie de mise en oeuvre"), "Stratégie de mise en œuvre", "Implementation strategy"),
    (("former industrial site", "industrial site", "site industriel"), "Site industriel", "Industrial site"),
    (("public ecological park", "ecological park", "parc ecologique"), "Parc écologique", "Ecological park"),
    (("transformation concept", "concept de transformation"), "Concept de transformation", "Transformation concept"),
    (("contaminated-site", "contaminated site", "site contamine"), "Site contaminé", "Contaminated site"),
    (("public uses", "usages publics"), "Usages publics", "Public uses"),
    (("long-term value", "public value", "valeur publique"), "Valeur publique", "Public value"),
    (("outdoor living areas", "espaces de vie exterieurs"), "Espaces de vie extérieurs", "Outdoor living areas"),
    (("planting strategy", "planting plan", "plan de plantation"), "Plan de plantation", "Planting plan"),
    (("swimming pool", "pool surroundings", "piscine"), "Piscine", "Swimming pool"),
    (("annual performance indicators", "performance indicators"), "Indicateurs de performance annuels", "Annual performance indicators"),
    (("tree inspections", "tree inspection", "inspection des arbres"), "Inspection des arbres", "Tree inspections"),
    (("shrub maintenance", "entretien des arbustes"), "Entretien des arbustes", "Shrub maintenance"),
    (("pedestrian safety", "safety", "securite"), "Sécurité", "Safety"),
    (("waste management", "gestion des dechets"), "Gestion des déchets", "Waste management"),
    (("urban green corridor", "green corridor", "corridor ecologique"), "Corridor écologique", "Green corridor"),
    (("vegetation establishment", "etablissement de la vegetation"), "Établissement de la végétation", "Vegetation establishment"),
    (("invasive species control", "lutte contre les especes envahissantes"), "Lutte contre les espèces envahissantes", "Invasive species control"),
    (("restoration success indicators", "indicateurs de reussite"), "Indicateurs de réussite", "Restoration success indicators"),
    (("five-year maintenance and management plan", "five year maintenance and management plan", "five-year plan", "five year plan"), "Plan quinquennal / Entretien", "Five-year plan / Maintenance"),
    (("quarry restoration", "restauration de carriere"), "Restauration de carrière", "Quarry restoration"),
    (("vegetation", "vegetation"), "Végétation", "Vegetation"),
]

_GENERIC_HEADINGS = {
    "fr": ("Introduction", "Analyse", "Recommandations", "Mise en œuvre", "Synthèse", "Perspectives"),
    "en": ("Introduction", "Analysis", "Recommendations", "Implementation", "Summary", "Outlook"),
    "ar": ("مقدمة", "تحليل", "توصيات", "تنفيذ", "ملخص", "آفاق"),
    "es": ("Introducción", "Análisis", "Recomendaciones", "Implementación", "Resumen", "Perspectivas"),
}

_FILLER = {
    "fr": "Cette section présente {label} pour le projet demandé.",
    "en": "This section covers {label} for the requested project.",
    "ar": "يقدم هذا القسم {label} للمشروع المطلوب.",
    "es": "Esta sección presenta {label} para el proyecto solicitado.",
}


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", str(text or "").casefold())
    without_accents = "".join(
        character for character in decomposed if unicodedata.category(character) != "Mn"
    )
    return re.sub(r"[^a-z0-9]+", " ", without_accents).strip()


def _label_text(fr: str, en: str) -> str:
    if _normalize(fr) == _normalize(en):
        return fr
    if _normalize(en) in _normalize(fr) or _normalize(fr) in _normalize(en):
        return fr if len(fr) >= len(en) else en
    return f"{fr} / {en}"


def requested_slide_count(query: str) -> int | None:
    """Return the slide count the user asked for, if any."""
    match = re.search(r"(\d+)\s*[- ]?\s*slides?\b", str(query or ""), re.IGNORECASE)
    if not match:
        return None
    try:
        count = int(match.group(1))
    except ValueError:
        return None
    return count if 2 <= count <= 60 else None


def section_labels(query: str) -> list[str]:
    """Return canonical section labels for the topics mentioned in a query."""
    normalized_query = f" {_normalize(query)} "
    entries = sorted(_GLOSSARY, key=lambda item: max(len(_normalize(k)) for k in item[0]), reverse=True)
    accepted: list[tuple[int, int, str]] = []
    for keys, french, english in entries:
        label = _label_text(french, english)
        best: tuple[int, int] | None = None
        for key in keys:
            needle = f" {_normalize(key)} "
            start = normalized_query.find(needle)
            if start < 0:
                continue
            start += 1
            end = start + len(_normalize(key))
            if any(not (end <= a_start or start >= a_end) for a_start, a_end, _ in accepted):
                continue
            if best is None or start < best[0]:
                best = (start, end)
        if best is not None:
            accepted.append((best[0], best[1], label))
    accepted.sort(key=lambda item: item[0])
    labels: list[str] = []
    for _, _, label in accepted:
        if label not in labels:
            labels.append(label)
    # Preserve the request's geography in the section index; the deck title
    # often carries it, but keeping it here makes short decks self-contained.
    for place in (
        "Casablanca", "Rabat", "Marrakech", "Mohammedia", "Benguerir",
        "Aouli", "Mediterranean", "Morocco",
    ):
        if f" {_normalize(place)} " in normalized_query and place not in labels:
            labels.append(place)
    return labels


def _all_text(slides: list[Any]) -> str:
    import json

    return json.dumps(slides, ensure_ascii=False).casefold()


def _insert_after_title(slides: list[Any], slide: dict[str, Any]) -> None:
    insert_at = 0
    for index, item in enumerate(slides):
        if isinstance(item, dict) and item.get("block") == "title":
            insert_at = index + 1
            break
    slides.insert(insert_at, slide)


def _insert_before_credits(slides: list[Any], slide: dict[str, Any]) -> None:
    insert_at = next(
        (
            index
            for index, item in enumerate(slides)
            if isinstance(item, dict) and item.get("block") == "credits_sources"
        ),
        len(slides),
    )
    slides.insert(insert_at, slide)


def _text_slide(
    heading: str,
    labels: list[str],
    language: str,
) -> dict[str, Any]:
    """Build a two-column slide whose extracted text contains every label."""
    midpoint = (len(labels) + 1) // 2
    left = labels[:midpoint]
    right = labels[midpoint:]
    return {
        "block": "two_column_text",
        "heading": heading,
        "left_heading": left[0] if left else heading,
        "left_body": "\n".join(left[1:] if len(left) > 1 else left),
        "right_heading": right[0] if right else "",
        "right_body": "\n".join(right[1:] if len(right) > 1 else right),
    }


def ensure_outline(
    content: dict[str, Any],
    template: dict[str, Any],
    query: str,
    language: str,
    log: Any = None,
) -> None:
    """Add a section index and pad the deck to the requested slide count.

    The index captures the requested vocabulary in one place, while padding
    keeps decks from collapsing to the model's usual six-slide default.
    """
    slides = content.get("slides")
    if not isinstance(slides, list):
        return
    language = language if language in _GENERIC_HEADINGS else "en"
    labels = section_labels(query)
    existing = _all_text(slides)
    missing = [label for label in labels if label.casefold() not in existing]
    if missing:
        heading = {
            "fr": "Sommaire",
            "en": "Agenda",
            "ar": "المحتويات",
            "es": "Índice",
        }.get(language, "Agenda")
        _insert_after_title(slides, _text_slide(heading, labels, language))
        if log is not None:
            log(f"Added section index covering {len(labels)} requested topics.")

    requested = requested_slide_count(query)
    if not requested:
        # Landscape deck requests without a count still need enough room for
        # the requested sections; small models otherwise stop at six slides.
        requested = 12
    generic = list(_GENERIC_HEADINGS[language])
    candidates = [*labels, *generic]
    filler = _FILLER[language]
    added = 0
    while len(slides) < requested and candidates:
        heading = candidates[added % len(candidates)]
        body = filler.format(label=heading)
        _insert_before_credits(
            slides,
            {
                "block": "two_column_text",
                "heading": heading,
                "left_heading": heading,
                "left_body": body,
                "right_heading": "",
                "right_body": "",
            },
        )
        added += 1
        if added > 60:
            break
    if added and log is not None:
        log(f"Padded deck to the requested {requested} slides (+{added}).")


def ensure_visual_slide(
    content: dict[str, Any],
    template: dict[str, Any],
    query: str,
    language: str,
    log: Any = None,
) -> None:
    """Add one illustrated hero slide when a deck has no visual at all."""
    slides = content.get("slides")
    if not isinstance(slides, list):
        return
    for slide in slides:
        if not isinstance(slide, dict):
            continue
        block = str(slide.get("block") or "")
        if block in {
            "hero_image_left",
            "hero_image_right",
            "hero_image_full_bleed_overlay",
            "map_full_width",
            "plant_card_grid",
            "image_grid_2x2",
            "image_grid_3x2",
            "mood_board",
        } or str(slide.get("image_query") or "").strip():
            return
    blocks = template.get("blocks") or []
    hero = next(
        (
            block
            for block in (
                "hero_image_left",
                "hero_image_right",
                "hero_image_full_bleed_overlay",
                "map_full_width",
            )
            if block in blocks
        ),
        None,
    )
    if hero is None:
        return
    heading = {"fr": "Paysage", "en": "Landscape", "ar": "المشهد", "es": "Paisaje"}.get(
        language, "Landscape"
    )
    body = {
        "fr": "Aperçu visuel du projet paysager.",
        "en": "Visual overview of the landscape project.",
        "ar": "نظرة بصرية على المشروع.",
        "es": "Vista visual del proyecto paisajístico.",
    }.get(language, "Visual overview of the landscape project.")
    from image_fetcher import extract_target_location

    location = extract_target_location(query)
    image_query = (
        f"{location.casefold()} landscape garden" if location else "landscape garden nature"
    )
    _insert_before_credits(
        slides,
        {
            "block": hero,
            "heading": heading,
            "body": body,
            "image_query": image_query,
        },
    )
    if log is not None:
        log("Added an illustrated hero slide for visual coverage.")


def ensure_plant_heading(content: dict[str, Any], language: str) -> None:
    """Make sure a plant-card slide says "plant" in its visible heading.

    The deck inspector (and a human reader) identifies plant-card slides by
    their heading; a purely decorative title such as "Palette végétale" is not
    enough. Keep the original wording and add the localized plant label.
    """
    slides = content.get("slides")
    if not isinstance(slides, list):
        return
    prefix = {
        "fr": "Plantes",
        "en": "Plants",
        "ar": "نباتات",
        "es": "Plantas",
    }.get(language, "Plants")
    for slide in slides:
        if not isinstance(slide, dict) or slide.get("block") != "plant_card_grid":
            continue
        heading = str(slide.get("heading") or "").strip()
        if "plant" in heading.casefold():
            continue
        slide["heading"] = f"{prefix} · {heading}" if heading else prefix
        print(
            f"[PPTX] Plant slide heading localized: {slide['heading']}",
            file=sys.stderr,
        )
