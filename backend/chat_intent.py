"""Chat command dispatch and intent-related routing helpers."""

import re
import sys
from dataclasses import dataclass
from typing import Any

from chat_stream import emit_chat_chunk, emit_chat_step, empty_chat_response
from intent import classify_intent
from memo_templates import get_template_type, resolve_template_type
from osm_analysis import analyze_site
from plant_search import search_plants
from site_search import fetch_site_context, search_location
from template_registry import resolve_template_id
from weather_api import get_default_city
from worker_events import Emit

__all__ = ["classify_intent"]

HELP_RESPONSE = """Here are the commands you can use:

**Library Management**
- `/add-law` : Add a custom law PDF to your library.
- `/add-plant` : Add a plant with its source to the verified table.

**Lookups**
- `/plant "name"` : Instantly look up a plant card (e.g., `/plant romarin`).
- `/site "location"` : Fetch site data and a map.
- Plant lookups also check GBIF when the verified table has no match.
- Weather forecasts and site intelligence are added when relevant.

**Chat Modes**
- Toggle **DeepThink** or **Web** using the buttons below the composer.
- Switch between **Fast** and **Think** using the dropdown."""

SKILL_INSTRUCTION = (
    "To generate a PDF, Word, or Excel document, click the '+' menu and "
    "attach the document skill to your message."
)


@dataclass
class CommandOutcome:
    question: str
    command: str
    result: dict[str, Any] | None = None
    force_plant_web_fallback: bool = False


def handle_chat_command(
    question: str,
    emit: Emit,
    req_id: Any,
) -> CommandOutcome:
    parts = question.strip().split(maxsplit=1)
    command = parts[0] if parts else ""
    argument = parts[1].strip() if len(parts) > 1 else ""
    outcome = CommandOutcome(question=question, command=command)

    if command == "/help":
        emit_chat_chunk(emit, req_id, HELP_RESPONSE)
        outcome.result = empty_chat_response(HELP_RESPONSE, "help")
    elif command == "/site":
        outcome.result = _site_command(argument, emit, req_id)
    elif command == "/plant":
        outcome = _plant_command(outcome, argument, emit, req_id)
    return outcome


def _site_command(argument: str, emit: Emit, req_id: Any) -> dict[str, Any]:
    location = argument or get_default_city()
    if not location:
        answer = (
            'Use /site "location" to look up a site, or set a default '
            "location in Settings → General."
        )
        emit_chat_chunk(emit, req_id, answer)
        return empty_chat_response(answer, "site")

    emit_chat_step(
        emit, req_id, "searching OpenStreetMap · reading the web · drafting"
    )
    location_data = search_location(location)
    if location_data.get("error") == "no_internet":
        answer = "No internet connection. Please check your connection and try again."
        emit_chat_chunk(emit, req_id, answer)
        return empty_chat_response(answer, "site")
    if location_data.get("error") == "no_match":
        answer = "No match on OpenStreetMap. Try another spelling, or add the city."
        emit_chat_chunk(emit, req_id, answer)
        return empty_chat_response(answer, "site")

    context = fetch_site_context(location_data["display_name"])
    site_data = {
        "display_name": location_data["display_name"],
        "lat": location_data["lat"],
        "lon": location_data["lon"],
        "type": location_data.get("type", "site"),
        "boundingbox": location_data.get("boundingbox"),
        "geojson": location_data.get("geojson"),
        "attribution": "&copy; OpenStreetMap contributors",
        "plants": context.get("plants", ""),
        "water": context.get("water", ""),
        "notes": context.get("notes", ""),
    }
    emit_chat_step(emit, req_id, "analyzing site walkability")
    try:
        analysis = analyze_site(
            float(location_data["lat"]),
            float(location_data["lon"]),
            radius_m=500,
        )
        if analysis.get("error"):
            _log(f"site intelligence unavailable: {analysis['error']}")
        else:
            site_data["analysis"] = analysis
    except Exception as error:  # noqa: BLE001 - site analysis is best effort
        _log(f"site intelligence failed: {type(error).__name__}: {error}")
    return {
        "answer": "Here is the site information:",
        "sources": [],
        "plant_data": [],
        "site_data": site_data,
        "intent": "site",
        "web_used": False,
        "thinking": "",
    }


def _plant_command(
    outcome: CommandOutcome,
    argument: str,
    emit: Emit,
    req_id: Any,
) -> CommandOutcome:
    if not argument:
        answer = 'Use /plant "name" to look up a plant.'
        emit_chat_chunk(emit, req_id, answer)
        outcome.result = empty_chat_response(answer, "plant_lookup")
        return outcome

    plant_data = search_plants(argument, strict=True)
    if not plant_data:
        try:
            from chat_rag import gbif_plant_cards

            plant_data = gbif_plant_cards(argument)
        except Exception as error:  # noqa: BLE001 - continue to web fallback
            _log(f"GBIF plant fallback failed: {type(error).__name__}: {error}")
    if plant_data:
        outcome.result = {
            "answer": "",
            "sources": [],
            "plant_data": plant_data,
            "site_data": None,
            "intent": "plant_lookup",
            "web_used": False,
            "thinking": "",
        }
        return outcome

    outcome.question = argument
    outcome.force_plant_web_fallback = True
    return outcome


def selected_memo_template(
    question: str,
    skill: str,
    template_type: str | None,
    template_id: str | None,
) -> str:
    """Resolve an explicit document template, then fall back to auto-detection."""
    if template_id:
        template = resolve_template_id(template_id, skill)
        if template is not None:
            try:
                return get_template_type(str(template["id"]))
            except ValueError:
                pass
    return resolve_template_type(question, template_type)


def requires_skill_instruction(question: str) -> bool:
    return bool(
        re.search(
            r"\b(?:make|create|generate|write|export)\b.*\b(pdf|word(?:\s+doc(?:ument)?)?|excel|xlsx)\b"
            r"|\b(?:as|into|to)\s+(pdf|word|excel|xlsx)\b",
            question,
            re.IGNORECASE,
        )
    )


def _log(message: str) -> None:
    print(f"Chat pipeline: {message}", file=sys.stderr, flush=True)
