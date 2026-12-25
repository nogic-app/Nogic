"""Focused coverage for installed worker capabilities and combo application."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import combo_actions
import model_capabilities


class ModelCapabilityTests(unittest.TestCase):
    def setUp(self):
        model_capabilities._cache = {}
        model_capabilities._cache_at = 0.0
        model_capabilities._cache_signature = ""

    def tearDown(self):
        model_capabilities._cache = {}
        model_capabilities._cache_at = 0.0
        model_capabilities._cache_signature = ""

    def test_two_billion_scout_reports_standard_capability_at_actual_size(self):
        self.assertEqual(model_capabilities.calculate_worker_tier(1.7, "scout"), 2)

    def test_missing_model_returns_unavailable_not_raises(self):
        """A saved-but-not-installed model returns available=False, not an exception."""
        from unittest.mock import patch
        from ollama._types import ResponseError
        import backend.model_queries as mq

        def fake_show(name):
            raise ResponseError("model 'gemma4:e2b' not found", 404)

        with patch.object(mq.ollama, "show", side_effect=fake_show):
            result = mq.get_model_capabilities("gemma4:e2b")
        self.assertFalse(result.get("available"))
        self.assertEqual(result.get("error"), "not_installed")
        self.assertEqual(result.get("model"), "gemma4:e2b")

    @patch("whisper_actions.get_whisper_models", return_value=["tiny"])
    @patch("model_capabilities.detect_model_size", return_value=4.0)
    @patch("model_capabilities.ollama.list")
    @patch("model_capabilities.get_settings")
    def test_worker_entries_report_installation_and_empty_models(
        self, get_settings, ollama_list, _size, _whisper
    ):
        get_settings.return_value = {
            "worker_supervisor_model": "",
            "worker_architect_model": "architect:4b",
            "worker_judge_model": "judge:4b",
            "worker_router_model": "router:4b",
            "worker_scout_model": "scout:4b",
            "worker_librarian_model": "nomic-embed-text",
            "worker_scribe_model": "tiny",
        }
        ollama_list.return_value = SimpleNamespace(
            models=[
                SimpleNamespace(model=name)
                for name in (
                    "architect:4b",
                    "judge:4b",
                    "router:4b",
                    "scout:4b",
                    "nomic-embed-text:latest",
                )
            ]
        )

        workers = model_capabilities.get_overall_tier()["workers"]

        self.assertEqual(workers["supervisor"], {
            "model": None, "size_b": None, "tier": 1, "installed": False,
        })
        self.assertTrue(workers["librarian"]["installed"])
        self.assertTrue(workers["scribe"]["installed"])
        self.assertTrue(workers["architect"]["installed"])

    @patch("whisper_actions.get_whisper_models", return_value=[])
    @patch("model_capabilities.ollama.list", side_effect=ConnectionError("offline"))
    @patch("model_capabilities.get_settings")
    def test_offline_ollama_reports_models_not_installed(
        self, get_settings, _ollama_list, _whisper
    ):
        get_settings.return_value = {
            f"worker_{role}_model": f"{role}:4b"
            for role in ("supervisor", "architect", "judge", "router", "scout")
        }
        get_settings.return_value.update({
            "worker_librarian_model": "embed",
            "worker_scribe_model": "tiny",
        })

        workers = model_capabilities.get_overall_tier()["workers"]

        self.assertTrue(all(not worker["installed"] for worker in workers.values()))


class ApplyComboTests(unittest.TestCase):
    def setUp(self):
        self.combo = {
            "id": "test_combo",
            "workers": {
                "supervisor": "supervisor:4b",
                "router": None,
                "architect": None,
                "judge": None,
                "scout": None,
                "librarian": None,
                "scribe": "tiny",
            },
        }

    @patch("combo_actions.save_setting")
    @patch("whisper_actions.get_whisper_models", return_value=["tiny"])
    @patch("combo_actions.ollama.show")
    @patch("combo_actions.ollama.list")
    def test_missing_models_are_reported_without_saving(
        self, ollama_list, _show, _whisper, save_setting
    ):
        ollama_list.return_value = SimpleNamespace(models=[])

        result = combo_actions.apply_combo(self.combo)

        self.assertEqual(result["missing_models"], [{
            "worker": "supervisor",
            "model": "supervisor:4b",
            "provider": "ollama",
        }])
        save_setting.assert_not_called()

    @patch("combo_actions.save_setting")
    @patch("whisper_actions.get_whisper_models", return_value=[])
    @patch("combo_actions.ollama.show")
    @patch("combo_actions.ollama.list")
    def test_missing_scribe_model_is_reported_without_saving(
        self, ollama_list, _show, _whisper, save_setting
    ):
        ollama_list.return_value = SimpleNamespace(
            models=[SimpleNamespace(model="supervisor:4b")]
        )

        result = combo_actions.apply_combo(self.combo)

        self.assertEqual(result["missing_models"], [{
            "worker": "scribe",
            "model": "tiny",
            "provider": "whisper",
        }])
        save_setting.assert_not_called()

    @patch("combo_actions.save_setting")
    @patch("whisper_actions.get_whisper_models", return_value=["tiny"])
    @patch("combo_actions.ollama.show")
    @patch("combo_actions.ollama.list")
    def test_installed_combo_writes_worker_and_supervisor_settings(
        self, ollama_list, show, _whisper, save_setting
    ):
        ollama_list.return_value = SimpleNamespace(
            models=[SimpleNamespace(model="supervisor:4b")]
        )

        result = combo_actions.apply_combo(self.combo)

        self.assertEqual(result, {"success": True})
        show.assert_called_once_with("supervisor:4b")
        self.assertEqual(save_setting.call_count, 8)
        save_setting.assert_any_call("worker_supervisor_model", "supervisor:4b")
        save_setting.assert_any_call("activeModel", "supervisor:4b")


if __name__ == "__main__":
    unittest.main()
