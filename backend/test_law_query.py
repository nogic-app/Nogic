import unittest
from unittest.mock import call, patch

from law_query import get_law_sources


class LawQueryTests(unittest.TestCase):
    def test_raw_question_is_searched_when_translation_has_no_matches(self):
        question = "What is the setback for a residential building?"
        raw_results = [{"content": "The setback is 4 meters."}]
        with patch(
            "law_query._translate_query", return_value="recul habitation permis"
        ), patch("law_query.search_law", side_effect=[[], raw_results]) as search:
            self.assertEqual(get_law_sources(question, "test-model"), raw_results)

        self.assertEqual(
            search.call_args_list,
            [
                call("recul habitation permis", limit=8),
                call(question, limit=8),
            ],
        )


if __name__ == "__main__":
    unittest.main()
