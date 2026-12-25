import unittest
from unittest.mock import patch

from worker_models import resolve_judge_model, resolve_supervisor_model


class WorkerModelResolutionTests(unittest.TestCase):
    def test_supervisor_uses_old_default_when_new_default_is_missing(self):
        with (
            patch("worker_models.get_installed_models", return_value=["gemma4:e2b"]),
            patch(
                "db.get_settings",
                return_value={"worker_supervisor_model": "qwen3.5:4b"},
            ),
        ):
            model = resolve_supervisor_model("qwen3.5:4b")

        self.assertEqual(model, "gemma4:e2b")

    def test_judge_uses_configured_model_when_installed(self):
        with (
            patch("worker_models.get_installed_models", return_value=["qwen3:4b"]),
            patch("db.get_settings", return_value={"worker_judge_model": "qwen3:4b"}),
        ):
            model = resolve_judge_model("qwen3:4b")

        self.assertEqual(model, "qwen3:4b")

    def test_supervisor_without_installed_models_reports_pull_guidance(self):
        with (
            patch("worker_models.get_installed_models", return_value=[]),
            patch(
                "db.get_settings",
                return_value={"worker_supervisor_model": "qwen3.5:4b"},
            ),self.assertRaisesRegex(RuntimeError, "ollama pull qwen3.5:4b")
        ):
            resolve_supervisor_model()


if __name__ == "__main__":
    unittest.main()
