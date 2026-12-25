"""Generate a Markdown summary for a golden evaluation run."""

from pathlib import Path
from typing import Any

CATEGORY_NAMES = {
    "law_rag": "Law RAG",
    "plant_rag": "Plant RAG",
    "la_knowledge": "LA Knowledge",
    "documents": "Documents",
    "routing": "Routing",
    "external_apis": "External APIs",
    "edge_cases": "Edge Cases",
}
RESULT_KINDS = frozenset(
    {
        "passed",
        "skipped",
        "invalid_test",
        "runner_error",
        "model_failure",
        "answer_failure",
    }
)


def result_kind(item: dict[str, Any]) -> str:
    """Classify a result without mixing invalid data with answer failures."""
    explicit = item.get("failure_kind")
    if explicit in RESULT_KINDS:
        return str(explicit)
    if item.get("skip") is True:
        return "skipped"
    reason = str(item.get("reason") or "")
    if reason.startswith("invalid_test:"):
        return "invalid_test"
    if item.get("pass") is True:
        return "passed"
    if item.get("status") == "error":
        lowered = reason.casefold()
        if "test exceeded" in lowered or "timed out" in lowered:
            return "runner_error"
        if reason.startswith(("RuntimeError", "ModelError")):
            return "model_failure"
        return "runner_error"
    return "answer_failure"


def _counts(items: list[dict[str, Any]]) -> dict[str, int]:
    kinds = [result_kind(item) for item in items]
    return {kind: kinds.count(kind) for kind in RESULT_KINDS}


def _pack_summary(items: list[dict[str, Any]], pack: str, label: str) -> str:
    pack_items = [
        item for item in items if item.get("pack", "universal") == pack
    ]
    passed = sum(1 for item in pack_items if result_kind(item) == "passed")
    scored = sum(1 for item in pack_items if result_kind(item) != "skipped")
    rate = passed / scored * 100 if scored else 0.0
    return f"- {label} Pass Rate: {passed}/{scored} ({rate:.1f}%)"


def _category_table(results: list[dict[str, Any]]) -> list[str]:
    lines = [
        "| Category | Pass | Fail | Skip | Rate |",
        "|----------|-----:|-----:|-----:|-----:|",
    ]
    for category, name in CATEGORY_NAMES.items():
        items = [item for item in results if item.get("category") == category]
        counts = _counts(items)
        passed = counts["passed"]
        failed = counts["answer_failure"]
        skipped = counts["skipped"]
        scored = passed + failed
        rate = f"{passed / scored * 100:.1f}%" if scored else "—"
        lines.append(f"| {name} | {passed} | {failed} | {skipped} | {rate} |")
    return lines


def _comparison(
    results: list[dict[str, Any]], previous: dict[str, Any] | None
) -> list[str]:
    lines = ["## Comparison to previous run"]
    if not previous:
        return lines + ["No previous results file was found."]
    prior_results = previous.get("results", [])
    prior_pass = {
        item.get("id") for item in prior_results if result_kind(item) == "passed"
    }
    prior_fail = {
        item.get("id")
        for item in prior_results
        if result_kind(item)
        in {"answer_failure", "runner_error", "model_failure", "invalid_test"}
    }
    current_pass = {
        item.get("id") for item in results if result_kind(item) == "passed"
    }
    current_fail = {
        item.get("id")
        for item in results
        if result_kind(item)
        in {"answer_failure", "runner_error", "model_failure", "invalid_test"}
    }
    new_passes = sorted(current_pass - prior_pass)
    new_failures = sorted(current_fail - prior_fail)
    old_scored = [
        item
        for item in prior_results
        if result_kind(item) in {"passed", "answer_failure"}
    ]
    new_scored = [
        item for item in results if result_kind(item) in {"passed", "answer_failure"}
    ]
    old_rate = sum(item.get("pass") is True for item in old_scored) / max(
        len(old_scored), 1
    )
    new_rate = sum(item.get("pass") is True for item in new_scored) / max(
        len(new_scored), 1
    )
    lines.append(f"- Previous run: `{previous.get('timestamp', 'unknown')}`")
    lines.append(f"- Δ overall: {(new_rate - old_rate) * 100:+.1f}%")
    lines.append(f"- New passes: {', '.join(new_passes) if new_passes else 'none'}")
    lines.append(
        f"- New failures: {', '.join(new_failures) if new_failures else 'none'}"
    )
    return lines


def _failure_section(
    title: str,
    items: list[dict[str, Any]],
    noun: str,
    status: str,
) -> list[str]:
    lines = [f"## {title}"]
    if not items:
        return lines + ["None.", ""]
    for category, name in CATEGORY_NAMES.items():
        grouped = sorted(
            (item for item in items if item.get("category") == category),
            key=lambda item: (item.get("status") != "error", item.get("score", 0)),
        )
        if not grouped:
            continue
        lines.append(f"### {name} — {len(grouped)} {noun}")
        for item in grouped:
            prompt = str(item.get("prompt", "")).replace('"', '\\"').replace("\n", " ")
            reason = str(item.get("reason") or "No reason provided").replace("\n", " ")
            lines.append(
                f'- `{item.get("id", "unknown")}`: "{prompt}" — '
                f"{status} ({reason})"
            )
    return lines + [""]


def generate_report(
    results: dict[str, Any],
    output_path: str | Path | None = None,
    previous: dict[str, Any] | None = None,
) -> str:
    """Build and optionally write the Markdown report; return its content."""
    timestamp = str(results.get("timestamp", "unknown"))
    items = results.get("results", [])
    counts = _counts(items)
    passed = counts["passed"]
    failed = counts["answer_failure"]
    skipped = counts["skipped"]
    invalid = counts["invalid_test"]
    runner_errors = counts["runner_error"]
    model_failures = counts["model_failure"]
    total = len(items)
    scored = sum(1 for item in items if result_kind(item) != "skipped")
    rate = passed / scored * 100 if scored else 0.0
    denominator = scored or 1
    lines = [
        f"# V1.3 Golden Eval Report — {timestamp}",
        "",
        "## Summary",
        f"- Total: {total}",
        f"- Passed: {passed} ({rate:.1f}%)",
        f"- Failed: {failed} ({failed / denominator * 100:.1f}%)",
        f"- Skipped: {skipped}",
        f"- Invalid tests: {invalid}",
        f"- Runner errors: {runner_errors}",
        f"- Model failures: {model_failures}",
        f"- Errors: {runner_errors + model_failures}",
        "",
        _pack_summary(items, "universal", "Universal"),
        _pack_summary(items, "data_dependent", "Data-Dependent"),
        "",
        "### By Category",
        *_category_table(items),
        "",
    ]
    by_kind: dict[str, list[dict[str, Any]]] = {
        kind: [item for item in items if result_kind(item) == kind]
        for kind in (
            "invalid_test",
            "runner_error",
            "model_failure",
            "answer_failure",
        )
    }
    lines.extend(
        _failure_section(
            "Invalid Tests", by_kind["invalid_test"], "invalid test(s)", "INVALID"
        )
    )
    lines.extend(
        _failure_section(
            "Runner Errors", by_kind["runner_error"], "runner error(s)", "RUNNER ERROR"
        )
    )
    lines.extend(
        _failure_section(
            "Model Failures",
            by_kind["model_failure"],
            "model failure(s)",
            "MODEL FAILURE",
        )
    )
    lines.extend(
        _failure_section(
            "Answer Failures",
            by_kind["answer_failure"],
            "failure(s)",
            "FAILED",
        )
    )
    durations = [
        float(item.get("duration_seconds", item.get("duration_sec", 0)))
        for item in items
    ]
    mean = sum(durations) / len(durations) if durations else 0.0
    slowest = max(
        items,
        key=lambda item: float(
            item.get("duration_seconds", item.get("duration_sec", 0))
        ),
        default=None,
    )
    lines.extend(["## Timing", f"- Mean per test: {mean:.1f}s"])
    if slowest:
        slow_duration = float(
            slowest.get("duration_seconds", slowest.get("duration_sec", 0))
        )
        lines.append(
            f"- Slowest: `{slowest.get('id', 'unknown')}` "
            f"({slow_duration:.1f}s)"
        )
    lines.extend(["", *_comparison(items, previous), ""])
    content = "\n".join(lines)
    if output_path is not None:
        destination = Path(output_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8")
    return content
