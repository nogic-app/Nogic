import unittest

from law_relevance import is_law_retrieval_relevant


class LawRetrievalRelevanceTests(unittest.TestCase):
    def test_strong_term_overlap_accepts_sparse_fixture_corpus(self):
        question = "What is the setback for a residential building?"
        sources = [
            {
                "law_name": "Sample Fixture Law",
                "content": (
                    "Article 1. The setback for a residential building is 4 meters."
                ),
                "country": "INT",
                "bm25_score": -3.75e-06,
            }
        ]

        self.assertTrue(is_law_retrieval_relevant(question, sources))

    def test_sparse_match_without_query_term_overlap_is_rejected(self):
        question = "What is the setback for a residential building?"
        sources = [
            {
                "law_name": "Sample Fixture Law",
                "content": "Article 1. Water quality standards apply to wetlands.",
                "country": "INT",
                "bm25_score": -3.75e-06,
            }
        ]

        self.assertFalse(is_law_retrieval_relevant(question, sources))


if __name__ == "__main__":
    unittest.main()
