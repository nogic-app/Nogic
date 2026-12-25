"""Run golden evals against the read-only chat pipeline."""

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from checkpoint import (
    final_path,
    load_partial,
    load_previous,
    save_partial,
    write_final,
)
from data_preflight import available_resources
from golden_loader import CATEGORIES, GOLDEN_DIR, PACKS, load_tests, quick_selection
from report_generator import generate_report, result_kind
from run_control import RunController
from test_runner import run_one as _run_one
from validate_golden import format_problems, validate_golden

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "docs" / "planning" / "v1.3"

# Re-exported for existing tests that import these helpers from this module.
_quick_selection = quick_selection


def _print_validation() -> bool:
    problems = validate_golden(GOLDEN_DIR)
    if not problems:
        print("All tests valid.")
        return True
    print(format_problems(problems))
    count = sum(len(items) for items in problems.values())
    print(f"\n{count} problem(s) found in {len(problems)} file(s).")
    return False


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--category", choices=CATEGORIES)
    parser.add_argument("--pack", choices=PACKS, default="all")
    parser.add_argument("--id", dest="test_id")
    parser.add_argument("--quick", action="store_true", help="Run at most 10 tests")
    parser.add_argument(
        "--limit",
        type=int,
        metavar="N",
        help="Run at most N tests from each pack",
    )
    parser.add_argument(
        "--resume", metavar="RUN_ID", help="Resume a partial checkpoint"
    )
    parser.add_argument(
        "--rerun",
        action="store_true",
        help="With --resume, rerun tests that already have results",
    )
    parser.add_argument(
        "--pause-file",
        type=Path,
        help="Pause before the next test while this file exists",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate the golden files and exit without evaluating",
    )
    return parser.parse_args()


def _limit_per_pack(
    tests: list[dict[str, Any]], limit: int
) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    selected: list[dict[str, Any]] = []
    for test in tests:
        pack = str(test.get("pack", "universal"))
        if counts.get(pack, 0) >= limit:
            continue
        selected.append(test)
        counts[pack] = counts.get(pack, 0) + 1
    return selected


def _upsert_result(
    results: list[dict[str, Any]], result: dict[str, Any]
) -> None:
    result_id = str(result.get("id"))
    for index, existing in enumerate(results):
        if str(existing.get("id")) == result_id:
            results[index] = result
            return
    results.append(result)


def _main() -> int:
    args = _parse_args()
    if not _print_validation():
        if not args.validate_only:
            print(
                "[EVAL] Refusing to start because the golden tests are invalid.",
                file=sys.stderr,
            )
        return 1
    if args.validate_only:
        return 0

    if args.resume:
        saved = load_partial(args.resume)
        if saved is None:
            print(
                f"[EVAL] No partial checkpoint found for run {args.resume!r}.",
                file=sys.stderr,
            )
            return 1
        run_id = args.resume
        timestamp = str(saved.get("timestamp") or run_id)
        category = saved.get("category")
        test_id = saved.get("test_id")
        pack = saved.get("pack", args.pack)
        quick = bool(saved.get("quick"))
        limit = saved.get("limit")
        planned_ids = [str(value) for value in saved.get("test_ids", [])]
        results = list(saved.get("results", []))
    else:
        run_id = datetime.now(UTC).strftime("%Y%m%d_%H%M%S_%f")
        timestamp = run_id
        category = args.category
        test_id = args.test_id
        pack = args.pack
        quick = args.quick
        limit = args.limit
        planned_ids = []
        results = []

    if limit is not None and limit <= 0:
        print("[EVAL] --limit must be greater than zero.", file=sys.stderr)
        return 2

    tests = load_tests(category, test_id, pack)
    if quick:
        tests = quick_selection(tests)
    if limit is not None and not planned_ids:
        tests = _limit_per_pack(tests, limit)
    if planned_ids:
        by_id = {str(test["id"]): test for test in tests}
        tests = [by_id[value] for value in planned_ids if value in by_id]
        if len(tests) != len(planned_ids):
            print(
                "[EVAL] Some checkpointed tests are no longer present in the "
                "golden files.",
                file=sys.stderr,
            )
    planned_ids = [str(test["id"]) for test in tests]
    completed_ids = {
        str(item.get("id")) for item in results if item.get("id") is not None
    }
    if args.resume and args.rerun:
        completed_ids.clear()

    state: dict[str, Any] = {
        "run_id": run_id,
        "timestamp": timestamp,
        "category": category,
        "test_id": test_id,
        "pack": pack,
        "quick": quick,
        "limit": limit,
        "test_ids": planned_ids,
        "results": results,
    }
    save_partial(state)
    controller = RunController()
    controller.install_signal_handler()
    print(
        f"[EVAL] {'Resuming' if args.resume else 'Starting'} run {run_id}: "
        f"{len(completed_ids)}/{len(planned_ids)} test(s) already completed.",
        file=sys.stderr,
        flush=True,
    )

    resources = available_resources()
    print(
        "[EVAL] Available resources: " + (", ".join(sorted(resources)) or "none"),
        file=sys.stderr,
    )
    total = len(planned_ids)
    planned_set = set(planned_ids)
    for index, test in enumerate(tests, 1):
        if controller.should_stop():
            break
        current_id = str(test["id"])
        if current_id in completed_ids:
            print(
                f"[EVAL] Skipping completed {current_id} ({index}/{total})",
                file=sys.stderr,
                flush=True,
            )
            continue
        if not controller.wait_for_pause(args.pause_file):
            break
        print(
            f"[EVAL] Running {test['category']} {current_id} ({index}/{total})...",
            file=sys.stderr,
            flush=True,
        )
        result = _run_one(test, resources)
        _upsert_result(results, result)
        completed_ids.add(current_id)
        state["results"] = results
        save_partial(state)
        if controller.should_stop():
            print(
                "[EVAL] Stop requested; checkpoint saved.",
                file=sys.stderr,
                flush=True,
            )
            break

    completed_count = sum(
        1 for result in results if str(result.get("id")) in planned_set
    )
    state["results"] = results
    save_partial(state)
    if completed_count < total:
        previous = load_previous(final_path(run_id))
        report_path = REPORT_DIR / f"EVAL_REPORT_{run_id}_partial.md"
        generate_report(
            {
                "timestamp": f"{timestamp} (partial)",
                "run_id": run_id,
                "pack": pack,
                "partial": True,
                "results": results,
            },
            report_path,
            previous,
        )
        print("Evaluation paused safely.")
        print(f"Completed: {completed_count}/{total}")
        print(f"Resume with: python evals/run_evals.py --resume {run_id}")
        return 0

    result_path = write_final(run_id, timestamp, results)
    previous = load_previous(result_path)
    report_path = REPORT_DIR / f"EVAL_REPORT_{run_id}.md"
    generate_report(
        {"timestamp": timestamp, "run_id": run_id, "pack": pack, "results": results},
        report_path,
        previous,
    )
    kinds = [result_kind(item) for item in results]
    passed = kinds.count("passed")
    failed = kinds.count("answer_failure")
    skipped = kinds.count("skipped")
    invalid = kinds.count("invalid_test")
    runner_errors = kinds.count("runner_error")
    model_failures = kinds.count("model_failure")
    for selected_pack, label in (
        ("universal", "Universal"),
        ("data_dependent", "Data-Dependent"),
    ):
        pack_results = [
            item
            for item in results
            if item.get("pack", "universal") == selected_pack
        ]
        pack_passed = sum(
            1 for item in pack_results if result_kind(item) == "passed"
        )
        pack_scored = sum(
            1 for item in pack_results if result_kind(item) != "skipped"
        )
        pack_rate = pack_passed / pack_scored * 100 if pack_scored else 0.0
        print(
            f"{label} Pass Rate: {pack_passed}/{pack_scored} "
            f"({pack_rate:.1f}%)"
        )
    print(
        f"[EVAL] {passed} passed; {failed} failed; {skipped} skipped; "
        f"{invalid} invalid; {runner_errors} runner errors; "
        f"{model_failures} model failures",
        file=sys.stderr,
    )
    print(f"[EVAL] Results: {result_path}")
    print(f"[EVAL] Report: {report_path}")
    return 1 if failed or invalid or runner_errors or model_failures else 0


if __name__ == "__main__":
    raise SystemExit(_main())
