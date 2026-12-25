"""Deterministic intent routing: general chat, law retrieval, or plant lookup.

General questions must never fall through to the law pipeline. Only a clear
law/urbanism signal reaches FTS5 retrieval, and only a plant signal reaches
the verified plant table. Everything else is answered without RAG.
"""

import logging
import re
import sys
import unicodedata

import ollama

from db import get_settings
from plant_search import is_plant_query

logger = logging.getLogger(__name__)

ROUTER_MODEL_DEFAULT = "qwen3:1.7b"
ROUTER_PROMPT = (
    "Classify the following user request into exactly ONE category: "
    "[LAW, PLANT, SITE, GENERAL]. Output only the category word. Request: {prompt}"
)
ROUTER_CATEGORIES = {
    "LAW": "law",
    "PLANT": "plant",
    "SITE": "site",
    "GENERAL": "general",
}

GENERAL_SYSTEM_PROMPT = (
    "You are Nogic, a local AI colleague for landscape architecture. "
    "Be concise and helpful."
)

GENERAL_HONESTY_NOTE = (
    "No law articles or plant rows were retrieved for this message. Answer "
    "from general knowledge, and do not invent legal citations or plant "
    "provenance."
)

# Strong legal/urbanism terms. Deliberately excludes generic words such as
# "plan", "site", "water", and "zone" so ordinary conversation stays general.
LAW_INTENT_WORDS = frozenset({
    "law", "laws", "legal", "legislation", "regulation", "regulations",
    "code", "codes",
    "decree", "statute", "statutes", "article", "articles", "loi", "lois",
    "dahir", "arrete", "jurisprudence", "tribunal", "infraction",
    "penalty", "amende", "compliance", "conformite",
    "urbanism", "urbanisme", "zoning", "permit", "permits", "permission",
    "authorization", "authorisation", "license", "licence", "declaration",
    "setback", "setbacks", "recul", "construction", "constructing",
    "building", "buildings", "batiment", "demolition", "heritage",
    "patrimoine", "monument", "monuments", "environment", "environnement",
    "discharge", "rejet", "assainissement", "sewage", "wastewater",
    "subdivision", "lotissement", "amenagement", "servitude", "servitudes",
    "easement", "fence", "cloture", "height", "hauteur", "facade",
    "frontage", "density", "densite", "coefficient", "cos", "cusr",
    "accessibility", "handicap", "photovoltaic", "photovoltaique", "solar",
    "agricultural", "agricole", "forest", "foret", "coastal", "littoral",
    "flood", "inondation", "seismic", "sismique", "thermal", "thermique",
    "pollution", "nuisance", "noise", "bruit", "signage", "enseigne",
    "advertising", "publicite", "expropriation", "preemption", "approval",
    "approbation", "parcel", "parcelle", "terrain", "emprise",
    "reglement", "reglementation",
})

# Multi-word signals that cannot be represented by a single token.
LAW_INTENT_PHRASES = (
    "moroccan law",
    "bulletin officiel",
    "public inquiry",
    "right of way",
    "building permit",
    "construction permit",
    "land use",
    "plan d amenagement",
    "plan d'amenagement",
    "coefficient d occupation",
    "solar panel",
    "solar panels",
    "environmental impact",
    "impact study",
    "etude d impact",
    "etude d'impact",
)
CONVERSATION_REFERENCE_PHRASES = (
    "my favorite",
    "i said",
    "remember",
    "earlier",
    "just said",
    "what did i say",
)

# The LA knowledge suite (and real users) often quote the rule itself and ask
# what it means. Those prompts mention legal-sounding words such as
# "accessibility" or "regulation", but the answer is already in the question;
# running law retrieval replaces it with unrelated articles.
SELF_CONTAINED_RULE_PHRASES = (
    "consider this rule",
    "consider this guidance",
    "consider this requirement",
    "given this rule",
    "according to the rule provided",
    "according to this rule",
)

# Explicit disclaimers that the question is not about local law. Without this,
# words such as "law" or "ADA" route a general design question to the law
# refusal path.
NON_LOCAL_LAW_PHRASES = (
    "not a statement of local law",
    "not local law",
    "not legal advice",
    "not a legal requirement",
    "for general guidance",
    "universal-design guidance",
    "universal design guidance",
)


def _normalize(text: str) -> str:
    """Lowercase, strip accents, and turn punctuation into spaces."""
    decomposed = unicodedata.normalize("NFD", text.casefold())
    without_accents = "".join(
        character
        for character in decomposed
        if unicodedata.category(character) != "Mn"
    )
    return re.sub(r"[^a-z0-9']+", " ", without_accents).strip()


def _classify_with_keywords(question: str) -> str:
    normalized = _normalize(question)
    if any(phrase in normalized for phrase in CONVERSATION_REFERENCE_PHRASES):
        return "general"
    if any(phrase in normalized for phrase in SELF_CONTAINED_RULE_PHRASES):
        return "general"
    if any(phrase in normalized for phrase in NON_LOCAL_LAW_PHRASES):
        return "general"
    words = set(normalized.split())
    if words & LAW_INTENT_WORDS:
        return "law"
    if any(phrase in normalized for phrase in LAW_INTENT_PHRASES):
        return "law"
    if is_plant_query(question):
        return "plant"
    return "general"


def _router_model_is_installed(model_name: str) -> bool:
    try:
        models = ollama.list().models
    except Exception:
        logger.warning("Could not check the Router model; using keyword classification.")
        return False
    return any(
        (getattr(model, "model", None) or getattr(model, "name", None))
        == model_name
        for model in models
    )


def _classify_with_router(question: str, model_name: str) -> str | None:
    if not _router_model_is_installed(model_name):
        return None

    try:
        response = ollama.generate(
            model=model_name,
            prompt=ROUTER_PROMPT.format(prompt=question),
            options={"temperature": 0},
        )
    except Exception:
        logger.warning("Ollama Router generation failed; using keyword classification.")
        return None
    category = getattr(response, "response", "").strip().upper()
    return ROUTER_CATEGORIES.get(category)


def _log_classification(intent: str, fallback: bool = False) -> None:
    suffix = " (keyword fallback)" if fallback else ""
    print(
        f"DEBUG ROUTER: Classified as {intent.upper()}{suffix}",
        file=sys.stderr,
        flush=True,
    )


def classify_intent(question: str) -> str:
    """Classify a request with the optional local Router, then keyword fallback."""
    settings = get_settings()
    # A quoted rule is self-contained: no retrieval can improve on it, and the
    # law path would answer from unrelated articles instead.
    if any(
        phrase in _normalize(question)
        for phrase in (*SELF_CONTAINED_RULE_PHRASES, *NON_LOCAL_LAW_PHRASES)
    ):
        _log_classification("general", fallback=True)
        return "general"
    if settings.get("enable_worker_routing", "true") == "true":
        model_name = settings.get("worker_router_model", ROUTER_MODEL_DEFAULT)
        if isinstance(model_name, str) and model_name.strip():
            try:
                routed_intent = _classify_with_router(question, model_name.strip())
                if routed_intent is not None:
                    if (
                        routed_intent != "law"
                        and _classify_with_keywords(question) == "law"
                    ):
                        _log_classification("law", fallback=True)
                        return "law"
                    _log_classification(routed_intent)
                    return routed_intent
            except Exception:
                logger.warning(
                    "Ollama Router failed; using keyword classification.",
                    exc_info=True,
                )

    intent = _classify_with_keywords(question)
    _log_classification(intent, fallback=True)
    return intent


def build_general_system_prompt() -> str:
    """Prompt for greetings and general questions that bypass RAG."""
    return (
        f"{GENERAL_SYSTEM_PROMPT}\n{GENERAL_HONESTY_NOTE}\n"
        "When the context quotes a design rule, guidance, or measurement, "
        "reuse its exact technical terms and figures so the answer stays "
        "traceable to that source. Keep the source's technical noun instead "
        "of replacing it with a near-synonym."
    )
