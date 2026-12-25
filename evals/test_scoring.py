"""Focused tests for requirement-aware eval scoring."""

import contextlib
import io
import json
import signal
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from checkpoint import load_partial, save_partial
from golden_loader import load_tests as load_golden_tests
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx_scoring import inspect_pptx
from report_generator import generate_report
from run_control import RunController
from run_evals import _limit_per_pack, _quick_selection, _run_one
from scoring import score_test
from validate_golden import validate_golden


class PptxScoringTests(unittest.TestCase):
    def _has_chart(self, *shapes):
        presentation = SimpleNamespace(
            slides=[SimpleNamespace(shapes=shapes)]
        )
        with patch("pptx.Presentation", return_value=presentation):
            return inspect_pptx(Path("sample.pptx"))[2]

    def _picture(self, filename="", description="", title="", content_type="image/jpeg"):
        labels = {"descr": description, "title": title}
        properties = SimpleNamespace(
            get=lambda name, default="": labels.get(name, default)
        )
        return SimpleNamespace(
            has_text_frame=False,
            has_table=False,
            shape_type=MSO_SHAPE_TYPE.PICTURE,
            image=SimpleNamespace(filename=filename, content_type=content_type),
            _element=SimpleNamespace(
                nvPicPr=SimpleNamespace(cNvPr=properties)
            ),
        )

    def test_native_chart_shape_is_detected(self):
        chart = SimpleNamespace(
            has_text_frame=False,
            has_table=False,
            has_chart=True,
            shape_type=MSO_SHAPE_TYPE.CHART,
        )
        self.assertTrue(self._has_chart(chart))

    def test_chart_or_graph_image_labels_are_detected(self):
        for picture in (
            self._picture(filename="chart.png"),
            self._picture(description="Graph of annual results"),
            self._picture(title="Chart"),
        ):
            with self.subTest(picture=picture):
                self.assertTrue(self._has_chart(picture))

    def test_unlabeled_png_is_not_counted_as_a_chart(self):
        self.assertFalse(self._has_chart(self._picture(content_type="image/png")))


class RequirementScoringTests(unittest.TestCase):
    def test_missing_resource_returns_skip_not_failure(self):
        result = score_test(
            {
                "id": "law_001",
                "requires": ["law_library"],
                "expected": {"type": "citation"},
            },
            {},
            set(),
        )
        self.assertEqual(
            result,
            {"pass": False, "skip": True, "reason": "missing: law_library"},
        )

    def test_available_resource_is_scored_normally(self):
        result = score_test(
            {
                "id": "plant_001",
                "requires": ["plant_table"],
                "expected": {"type": "content_match", "must_contain": ["Lavandula"]},
            },
            {"content": "Lavandula stoechas"},
            {"plant_table"},
        )
        self.assertTrue(result["pass"])
        self.assertNotIn("skip", result)

    def test_api_score_checks_structured_site_map_and_attribution(self):
        result = score_test(
            {
                "id": "api_site_001",
                "expected": {
                    "type": "api_response",
                    "must_contain": ["lat", "lon"],
                    "attribution": ["OpenStreetMap"],
                    "must_have_coordinates": True,
                    "must_have_map": True,
                },
            },
            {
                "content": "Site map is ready.",
                "site_data": {
                    "lat": 33.59,
                    "lon": -7.62,
                    "attribution": "&copy; OpenStreetMap contributors",
                },
            },
        )
        self.assertTrue(result["pass"])

    def test_runner_skips_without_starting_pipeline(self):
        test = {
            "id": "law_001",
            "category": "law_rag",
            "prompt": "Find a Moroccan law article.",
            "requires": ["law_library"],
            "expected": {"type": "citation"},
        }
        with patch("test_runner.subprocess.run") as run_worker:
            result = _run_one(test, set())
        self.assertTrue(result["skip"])
        self.assertEqual(result["status"], "skipped")
        run_worker.assert_not_called()

    def test_runner_skips_cases_excluded_for_the_configured_model(self):
        test = {
            "id": "document_003",
            "category": "documents",
            "prompt": "Generate a chart.",
            "skip_for_models": ["QWEN3:1.7B"],
            "expected": {"type": "file_generated"},
        }
        with patch("test_runner.subprocess.run") as run_worker:
            result = _run_one(test, set())
        self.assertTrue(result["skip"])
        self.assertEqual(result["status"], "skipped")
        self.assertIn("qwen3:1.7b", result["reason"])
        run_worker.assert_not_called()

    def test_data_dependent_runner_passes_fixture_paths_to_worker(self):
        test = {
            "id": "fixture_case",
            "category": "law_rag",
            "pack": "data_dependent",
            "prompt": "Find the sample fixture.",
            "expected": {"type": "content_match", "must_contain": ["sample"]},
        }
        worker_result = {
            "content": "sample fixture",
            "worker_steps": [],
        }
        with tempfile.TemporaryDirectory() as temporary, patch(
            "test_runner.tempfile.gettempdir", return_value=temporary
        ), patch(
            "test_runner.subprocess.run",
            return_value=type(
                "Process",
                (),
                {
                    "stdout": "__NOGIC_EVAL_RESULT__"
                    + json.dumps(worker_result),
                    "stderr": "",
                    "returncode": 0,
                },
            )(),
        ) as run_worker:
            result = _run_one(test, set())
        self.assertTrue(result["pass"])
        self.assertEqual(result["pack"], "data_dependent")
        environment = run_worker.call_args.kwargs["env"]
        self.assertTrue(environment["NOGIC_EVAL_LAW_FIXTURE"].endswith("sample_law.txt"))
        self.assertTrue(
            environment["NOGIC_EVAL_PLANTS_FIXTURE"].endswith("sample_plants.json")
        )
        self.assertEqual(
            environment["NOGIC_EVAL_SUPERVISOR_MODEL"], "qwen3:1.7b"
        )

    def test_unsupported_type_is_an_invalid_test_not_a_crash(self):
        result = score_test(
            {"id": "law_076", "expected": {"type": "clarification"}},
            {},
            set(),
        )
        self.assertEqual(
            result,
            {
                "pass": False,
                "skip": False,
                "score": 0.0,
                "reason": "invalid_test: unsupported expected.type 'clarification'",
            },
        )

    def test_invalid_test_is_reported_without_starting_the_pipeline(self):
        test = {
            "id": "law_076",
            "category": "law_rag",
            "prompt": "Quel est le recul obligatoire pour ma clôture ?",
            "expected": {"type": "clarification"},
        }
        with patch("test_runner.subprocess.run") as run_worker:
            result = _run_one(test, set())
        self.assertEqual(result["status"], "invalid_test")
        self.assertEqual(result["failure_kind"], "invalid_test")
        run_worker.assert_not_called()

    def test_unsupported_type_wins_over_a_missing_resource(self):
        result = score_test(
            {
                "id": "law_076",
                "requires": ["law_library"],
                "expected": {"type": ["not", "hashable"]},
            },
            {},
            set(),
        )
        self.assertEqual(
            result,
            {
                "pass": False,
                "skip": False,
                "score": 0.0,
                "reason": (
                    "invalid_test: unsupported expected.type "
                    "['not', 'hashable']"
                ),
            },
        )

    def test_validator_groups_problems_by_filename(self):
        with tempfile.TemporaryDirectory() as temporary:
            golden = Path(temporary)
            (golden / "law_rag.json").write_text(
                json.dumps(
                    [
                        {
                            "id": "law_001",
                            "category": "law_rag",
                            "modes": {"think": False, "web": False},
                            "expected": {"type": "citation"},
                        },
                        {
                            "id": "law_001",
                            "category": "law_rag",
                            "modes": {"think": False, "skill": True},
                            "expected": {"type": "clarification"},
                        },
                    ]
                ),
                encoding="utf-8",
            )
            problems = validate_golden(golden)
        self.assertIn("law_rag.json", problems)
        joined = "\n".join(problems["law_rag.json"])
        self.assertIn("duplicate id", joined)
        self.assertIn("unsupported expected.type 'clarification'", joined)

    def test_validator_rejects_malformed_model_skip_list(self):
        with tempfile.TemporaryDirectory() as temporary:
            golden = Path(temporary)
            (golden / "routing.json").write_text(
                json.dumps(
                    [
                        {
                            "id": "routing_001",
                            "category": "routing",
                            "prompt": "Hello",
                            "modes": {},
                            "expected": {"type": "content_match"},
                            "skip_for_models": [" ", 3],
                        }
                    ]
                ),
                encoding="utf-8",
            )
            problems = validate_golden(golden)
        self.assertIn(
            "skip_for_models must be an array of non-empty strings",
            "\n".join(problems["routing.json"]),
        )

    def test_sigint_handler_requests_stop(self):
        controller = RunController()
        original = signal.getsignal(signal.SIGINT)
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                controller.install_signal_handler()
                signal.raise_signal(signal.SIGINT)
        finally:
            signal.signal(signal.SIGINT, original)
        self.assertTrue(controller.should_stop())

    def test_checkpoint_round_trips_required_fields(self):
        with tempfile.TemporaryDirectory() as temporary, patch(
            "checkpoint.RESULTS_DIR", Path(temporary)
        ):
            save_partial(
                {
                    "run_id": "run_1",
                    "results": [
                        {"id": "law_001", "category": "law_rag", "pass": True}
                    ],
                }
            )
            loaded = load_partial("run_1")
        self.assertIsNotNone(loaded)
        entry = loaded["results"][0]
        self.assertEqual(entry["id"], "law_001")
        self.assertEqual(entry["duration_sec"], 0.0)
        self.assertIn("timestamp", entry)

    def test_report_lists_invalid_tests_separately(self):
        report = generate_report(
            {
                "timestamp": "test",
                "results": [
                    {
                        "id": "bad",
                        "category": "law_rag",
                        "pass": False,
                        "failure_kind": "invalid_test",
                        "reason": "invalid_test: unsupported expected.type 'x'",
                    },
                    {
                        "id": "runner",
                        "category": "law_rag",
                        "pass": False,
                        "status": "error",
                        "failure_kind": "runner_error",
                        "reason": "Test exceeded 90s",
                    },
                    {
                        "id": "model",
                        "category": "law_rag",
                        "pass": False,
                        "status": "error",
                        "failure_kind": "model_failure",
                        "reason": "RuntimeError: worker failed",
                    },
                    {
                        "id": "answer",
                        "category": "law_rag",
                        "pass": False,
                        "failure_kind": "answer_failure",
                        "reason": "Missing required text",
                    },
                ],
            }
        )
        self.assertIn("## Invalid Tests", report)
        self.assertIn("## Runner Errors", report)
        self.assertIn("## Model Failures", report)
        self.assertIn("## Answer Failures", report)
        answer_section = report.split("## Answer Failures", 1)[1].split(
            "## Timing", 1
        )[0]
        self.assertNotIn("`bad`", answer_section)
        self.assertIn("`answer`", answer_section)

    def test_report_counts_skips_separately(self):
        report = generate_report(
            {
                "timestamp": "test",
                "results": [
                    {"id": "p1", "category": "plant_rag", "pass": True},
                    {
                        "id": "p2",
                        "category": "plant_rag",
                        "pass": False,
                        "reason": "incorrect",
                    },
                    {
                        "id": "l1",
                        "category": "law_rag",
                        "pass": False,
                        "skip": True,
                        "status": "skipped",
                        "reason": "missing: law_library",
                    },
                ],
            }
        )
        self.assertIn("- Skipped: 1", report)
        self.assertIn("| Plant RAG | 1 | 1 | 0 | 50.0% |", report)
        self.assertIn("| Law RAG | 0 | 0 | 1 | — |", report)

    def test_report_separates_pack_pass_rates(self):
        report = generate_report(
            {
                "timestamp": "test",
                "results": [
                    {
                        "id": "universal",
                        "category": "routing",
                        "pack": "universal",
                        "pass": True,
                    },
                    {
                        "id": "data",
                        "category": "plant_rag",
                        "pack": "data_dependent",
                        "pass": False,
                        "reason": "incorrect",
                    },
                ],
            }
        )
        self.assertIn("- Universal Pass Rate: 1/1 (100.0%)", report)
        self.assertIn("- Data-Dependent Pass Rate: 0/1 (0.0%)", report)

    def test_loader_defaults_missing_pack_and_filters_cases(self):
        with tempfile.TemporaryDirectory() as temporary:
            golden = Path(temporary)
            (golden / "routing.json").write_text(
                json.dumps(
                    [
                        {
                            "id": "universal_case",
                            "pack": "universal",
                            "category": "routing",
                            "prompt": "Hello",
                            "modes": {},
                            "expected": {"type": "content_match"},
                        },
                        {
                            "id": "legacy_case",
                            "category": "routing",
                            "prompt": "Hi",
                            "modes": {},
                            "expected": {"type": "content_match"},
                        },
                        {
                            "id": "data_case",
                            "pack": "data_dependent",
                            "category": "routing",
                            "prompt": "Search the fixture",
                            "modes": {},
                            "expected": {"type": "content_match"},
                        },
                    ]
                ),
                encoding="utf-8",
            )
            with patch("golden_loader.GOLDEN_DIR", golden):
                universal = load_golden_tests(None, None, "universal")
                data_dependent = load_golden_tests(None, None, "data_dependent")
                all_tests = load_golden_tests(None, None)
        self.assertEqual(
            [test["id"] for test in universal],
            ["universal_case", "legacy_case"],
        )
        self.assertEqual([test["id"] for test in data_dependent], ["data_case"])
        self.assertEqual(len(all_tests), 3)
        self.assertEqual(universal[1]["pack"], "universal")

    def test_quick_selection_round_robins_categories(self):
        tests = [
            {"id": f"{category}_{index}", "category": category}
            for category in ("external_apis", "la_knowledge", "plant_rag", "routing")
            for index in range(5)
        ]
        selected = _quick_selection(tests)
        counts = {
            category: sum(test["category"] == category for test in selected)
            for category in ("external_apis", "la_knowledge", "plant_rag", "routing")
        }
        self.assertEqual(len(selected), 10)
        self.assertEqual(
            counts,
            {
                "external_apis": 3,
                "la_knowledge": 3,
                "plant_rag": 2,
                "routing": 2,
            },
        )

    def test_limit_applies_independently_to_each_pack(self):
        tests = [
            {"id": "universal_1", "pack": "universal"},
            {"id": "data_1", "pack": "data_dependent"},
            {"id": "universal_2", "pack": "universal"},
            {"id": "data_2", "pack": "data_dependent"},
            {"id": "data_3", "pack": "data_dependent"},
        ]
        selected = _limit_per_pack(tests, 1)
        self.assertEqual(
            [test["id"] for test in selected], ["universal_1", "data_1"]
        )


if __name__ == "__main__":
    unittest.main()
