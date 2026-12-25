"""Content-shape normalization: model-shaped slides become renderer slides."""

import unittest


class ContentNormalizationTests(unittest.TestCase):
    def test_nested_content_cards_and_missing_title_are_normalized(self):
        from pptx_content_parser import _normalize_deck

        deck = {
            "slides": [
                {"block": "title", "slots": {"heading": {"position": "center"}}},
                {
                    "block": "two_column_text",
                    "content": {"left_heading": "A", "left_body": "B"},
                },
                {
                    "block": "stat_cards",
                    "content": {
                        "card1": {"value": "1", "label": "x"},
                        "card2": {"value": "2", "label": "y"},
                    },
                },
            ]
        }
        _normalize_deck(deck, "Un jardin à Casablanca")
        slides = deck["slides"]
        self.assertEqual(slides[0]["heading"], "Un jardin à Casablanca")
        self.assertNotIn("slots", slides[0])
        self.assertEqual(slides[1]["left_heading"], "A")
        self.assertNotIn("content", slides[1])
        self.assertEqual(len(slides[2]["cards"]), 2)
        self.assertNotIn("card1", slides[2])

    def test_nested_steps_are_collected_into_a_list(self):
        from pptx_content_parser import _normalize_deck

        deck = {
            "slides": [
                {
                    "block": "numbered_steps",
                    "heading": "Plan",
                    "content": {
                        "step1": {"heading": "Soil", "body": "Drain it."},
                        "step2": {"heading": "Sun", "body": "Full sun."},
                        "step3": {"heading": "Water", "body": "Little."},
                    },
                }
            ]
        }
        _normalize_deck(deck, "Un jardin à Casablanca")
        slide = deck["slides"][0]
        self.assertEqual(len(slide["steps"]), 3)
        self.assertEqual(slide["steps"][0]["heading"], "Soil")
        self.assertNotIn("step1", slide)


if __name__ == "__main__":
    unittest.main()
