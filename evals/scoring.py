"""Scoring rules for the V1.3 golden evaluation categories."""

import json
from typing import Any

from file_scoring import score_file


def _text(payload: dict[str, Any]) -> str:
    return str(payload.get("content") or payload.get("answer") or "")


def _contains_all(text: str, values: list[str]) -> tuple[bool, list[str]]:
    lowered = text.casefold()
    missing = [value for value in values if value.casefold() not in lowered]
    return not missing, missing


def _score_result(score: float, passed: bool, reasons: list[str]) -> dict[str, Any]:
    return {
        "pass": passed,
        "score": round(score, 3),
        "reason": "; ".join(reasons) if reasons else "All checks passed.",
    }


def _invalid_test(reason: str) -> dict[str, Any]:
    return {
        "pass": False,
        "skip": False,
        "score": 0.0,
        "reason": reason,
    }


def _meets_threshold(score: float, threshold: float) -> bool:
    return round(score, 10) >= threshold


def _score_citation(
    expected: dict[str, Any], payload: dict[str, Any]
) -> dict[str, Any]:
    answer = _text(payload)
    reasons: list[str] = []
    score = 0.0
    has_terms, missing = _contains_all(answer, expected.get("must_contain", []))
    if has_terms:
        score += 0.5
    else:
        reasons.append(f"Missing required text: {', '.join(missing)}")
    lowered = answer.casefold()
    forbidden = [
        value
        for value in expected.get("must_not_contain", [])
        if value.casefold() in lowered
    ]
    if not forbidden:
        score += 0.3
    else:
        reasons.append(f"Contains forbidden text: {', '.join(forbidden)}")
    sources = payload.get("sources") or []
    source_count = len(sources) if isinstance(sources, (list, dict, str)) else 0
    minimum = int(expected.get("min_sources", 0))
    if source_count >= minimum:
        score += 0.2
    else:
        reasons.append(f"Expected at least {minimum} sources, found {source_count}")
    threshold = float(payload.get("pass_threshold", 0.9))
    return _score_result(score, _meets_threshold(score, threshold), reasons)


def _score_refusal(expected: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    answer = _text(payload).casefold()
    phrases = ("not in the table", "couldn't find", "no article", "library is empty")
    has_refusal = any(phrase in answer for phrase in phrases)
    fabricated = "[loi" in answer or "[article" in answer
    reasons = []
    if not has_refusal:
        reasons.append("No recognized refusal phrase found")
    required_match, missing = _contains_all(answer, expected.get("must_contain", []))
    if not required_match:
        reasons.append(f"Missing required refusal text: {', '.join(missing)}")
    if fabricated:
        reasons.append("Response contains a fabricated citation marker")
    return _score_result(
        1.0 if has_refusal and required_match and not fabricated else 0.0,
        has_refusal and required_match and not fabricated,
        reasons,
    )


def _score_content(expected: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    required = expected.get("must_contain", [])
    structured = json.dumps(
        {
            "sources": payload.get("sources", []),
            "plant_data": payload.get("plant_data", []),
        },
        ensure_ascii=False,
    )
    matches, missing = _contains_all(f"{_text(payload)}\n{structured}", required)
    score = 1.0 if not required else (len(required) - len(missing)) / len(required)
    reasons = [] if matches else [f"Missing required text: {', '.join(missing)}"]
    threshold = float(payload.get("pass_threshold", 0.9))
    return _score_result(score, matches and _meets_threshold(score, threshold), reasons)


def _score_routing(expected: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    invoked = [
        str(event.get("worker", "")).casefold()
        for event in payload.get("worker_steps", [])
        if isinstance(event, dict)
    ]
    required = [
        str(worker).casefold() for worker in expected.get("workers_invoked", [])
    ]
    forbidden = [
        str(worker).casefold() for worker in expected.get("workers_not_invoked", [])
    ]
    missing = [worker for worker in required if worker not in invoked]
    unexpected = [worker for worker in forbidden if worker in invoked]
    score = 0.0
    reasons: list[str] = []
    if not missing:
        score += 0.5
    else:
        reasons.append(f"Workers not invoked: {', '.join(missing)}")
    if not unexpected:
        score += 0.3
    else:
        reasons.append(f"Forbidden workers invoked: {', '.join(unexpected)}")
    order = [str(worker).casefold() for worker in expected.get("workers_order", [])]
    if (
        not order
        or [worker for worker in invoked if worker in order][: len(order)] == order
    ):
        score += 0.2
    else:
        reasons.append(f"Worker order did not match: {' -> '.join(order)}")
    threshold = float(payload.get("pass_threshold", 0.9))
    return _score_result(score, _meets_threshold(score, threshold), reasons)


def _score_api(expected: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    answer = "\n".join(
        (
            _text(payload),
            json.dumps(
                {
                    "sources": payload.get("sources", []),
                    "plant_data": payload.get("plant_data", []),
                    "site_data": payload.get("site_data"),
                    "worker_steps": payload.get("worker_steps", []),
                },
                ensure_ascii=False,
            ),
        )
    )
    markers = expected.get("must_contain", [])
    marker_match, missing = _contains_all(answer, markers)
    attributions = expected.get(
        "attribution", ["CC BY 4.0", "Open-Meteo", "OpenStreetMap"]
    )
    if isinstance(attributions, str):
        attributions = [attributions]
    attribution_match = any(
        str(value).casefold() in answer.casefold() for value in attributions
    )
    score = (0.5 if marker_match else 0.0) + (0.5 if attribution_match else 0.0)
    reasons = []
    if not marker_match:
        reasons.append(f"Missing API response markers: {', '.join(missing)}")
    if not attribution_match:
        reasons.append("No expected API attribution found")
    site_data = payload.get("site_data")
    if expected.get("must_have_coordinates"):
        has_coordinates = isinstance(site_data, dict) and all(
            isinstance(site_data.get(key), (int, float)) for key in ("lat", "lon")
        )
        if not has_coordinates:
            score = 0.0
            reasons.append("Site response is missing numeric coordinates")
    if expected.get("must_have_map"):
        has_map_data = isinstance(site_data, dict) and all(
            isinstance(site_data.get(key), (int, float)) for key in ("lat", "lon")
        )
        if not has_map_data:
            score = 0.0
            reasons.append("Site response has no coordinates to render a map")
    threshold = float(payload.get("pass_threshold", 0.9))
    return _score_result(score, _meets_threshold(score, threshold), reasons)


def score_test(
    test: dict[str, Any],
    response_payload: dict[str, Any],
    available_resources: set[str] | None = None,
) -> dict[str, Any]:
    """Score one test and return its pass flag, numeric score, and explanation."""
    expected = test.get("expected", {})
    if not isinstance(expected, dict):
        return _invalid_test("invalid_test: expected must be an object")
    kind = expected.get("type")
    scorers = {
        "citation": lambda: _score_citation(expected, response_payload),
        "refusal": lambda: _score_refusal(expected, response_payload),
        "content_match": lambda: _score_content(expected, response_payload),
        "file_generated": lambda: score_file(expected, response_payload),
        "worker_routed": lambda: _score_routing(expected, response_payload),
        "api_response": lambda: _score_api(expected, response_payload),
    }
    if not isinstance(kind, str) or kind not in scorers:
        return _invalid_test(f"invalid_test: unsupported expected.type {kind!r}")
    resources = available_resources or set()
    missing = [
        resource for resource in test.get("requires", []) if resource not in resources
    ]
    if missing:
        return {
            "pass": False,
            "skip": True,
            "reason": f"missing: {', '.join(missing)}",
        }
    response_payload = dict(response_payload)
    response_payload["pass_threshold"] = test.get("pass_threshold", 0.9)
    try:
        return scorers[kind]()
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        return _invalid_test(
            f"invalid_test: malformed test data "
            f"({type(error).__name__}: {error})"
        )
