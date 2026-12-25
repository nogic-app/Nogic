import json
import unittest
from unittest.mock import patch

import model_queries


class ModelStatusTests(unittest.TestCase):
    def _response(self, payload):
        response = unittest.mock.MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.read.return_value = json.dumps(payload).encode()
        return response

    @patch("model_queries.urllib.request.urlopen")
    def test_selected_model_loaded_is_active(self, urlopen):
        urlopen.side_effect = [
            self._response({"models": [{"name": "supervisor:latest"}]}),
            self._response({"models": [{"model": "supervisor:latest"}]}),
        ]

        result = model_queries.get_ollama_status("supervisor")

        self.assertEqual(result["status"], "active")
        self.assertEqual(
            [call.args[0].full_url for call in urlopen.call_args_list],
            [
                "http://127.0.0.1:11434/api/tags",
                "http://127.0.0.1:11434/api/ps",
            ],
        )

    @patch("model_queries.urllib.request.urlopen")
    def test_running_ollama_without_selected_model_loaded_is_sleeping(self, urlopen):
        urlopen.side_effect = [
            self._response({"models": [{"name": "supervisor:latest"}]}),
            self._response({"models": [{"model": "other:latest"}]}),
        ]

        result = model_queries.get_ollama_status("supervisor")

        self.assertEqual(result["status"], "sleeping")

    @patch("model_queries.urllib.request.urlopen", side_effect=ConnectionError("offline"))
    def test_connection_error_is_offline(self, _urlopen):
        result = model_queries.get_ollama_status("supervisor")

        self.assertEqual(result["status"], "offline")
