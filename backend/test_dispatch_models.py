import unittest
from types import SimpleNamespace
from unittest.mock import patch

from dispatch_models import check_embedding_model


class CheckEmbeddingModelTests(unittest.TestCase):
    def test_returns_false_when_ollama_list_fails(self):
        with patch("dispatch_models.ollama.list", side_effect=RuntimeError("offline")):
            result = check_embedding_model("nomic-embed-text")

        self.assertEqual(result, {"installed": False})

    def test_handles_an_empty_installed_model_list(self):
        with patch(
            "dispatch_models.ollama.list",
            return_value=SimpleNamespace(models=[]),
        ):
            result = check_embedding_model("nomic-embed-text")

        self.assertEqual(result, {"installed": False})


if __name__ == "__main__":
    unittest.main()
