"""Chart provenance guards: invented values must never reach a slide chart."""

import unittest

from pptx_chart_grounder import (
    _deck_plant_chart_spec,
    _grounded_chart_values,
    _strip_ungrounded_charts,
)
from pptx_judge import _deck_has_content
from pptx_slide_planner import _prune_empty_chart_slides


class ChartGroundingTests(unittest.TestCase):
    def test_accepts_values_present_in_context(self):
        spec = {"data": {"labels": ["A", "B"], "values": [1.2, 0.8]}}
        self.assertTrue(
            _grounded_chart_values(spec, "Heights are 1.2 m and 0.8 m.")
        )

    def test_rejects_invented_values(self):
        spec = {"data": {"labels": ["A", "B"], "values": [10, 15]}}
        self.assertFalse(
            _grounded_chart_values(spec, "Plants need little water in summer.")
        )

    def test_allows_any_spec_without_context(self):
        spec = {"data": {"labels": ["A", "B"], "values": [10, 15]}}
        self.assertTrue(_grounded_chart_values(spec, None))
        self.assertTrue(_grounded_chart_values(spec, "   "))

    def test_strip_only_removes_ungrounded_specs(self):
        ungrounded = {
            "type": "bar",
            "data": {"labels": ["A", "B"], "values": [10, 15]},
        }
        grounded = {
            "type": "bar",
            "data": {"labels": ["A", "B"], "values": [1.2, 0.8]},
        }
        deck = {
            "slides": [
                {"block": "chart_left_bullets_right", "chart_spec": ungrounded},
                {"block": "chart_left_bullets_right", "chart_spec": grounded},
                {"block": "title", "heading": "Plants"},
            ]
        }
        _strip_ungrounded_charts(deck, "Heights are 1.2 m and 0.8 m.")
        self.assertNotIn("chart_spec", deck["slides"][0])
        self.assertIs(deck["slides"][1]["chart_spec"], grounded)

    def test_blank_rewrite_is_not_adopted(self):
        empty = {"slides": [{}, {}, {}, {}]}
        self.assertFalse(_deck_has_content(empty))

    def test_readable_rewrite_is_adopted(self):
        deck = {
            "slides": [
                {"block": "title", "heading": "Drought-Tolerant Plants"},
                {"block": "two_column_text", "left": "Olive trees"},
                {"block": "credits_sources", "heading": "Credits / Sources"},
            ]
        }
        self.assertTrue(_deck_has_content(deck))

    def test_deck_plant_chart_uses_verified_csv_heights(self):
        deck = {
            "slides": [
                {
                    "block": "plant_card_grid",
                    "plants": [
                        {"latin_name": "Lavandula stoechas"},
                        {"latin_name": "Olea europaea"},
                    ],
                }
            ]
        }
        spec = _deck_plant_chart_spec(deck, "plantes pour un jardin sec")
        self.assertIsNotNone(spec)
        self.assertEqual(len(spec["data"]["values"]), 2)
        self.assertIn("Hauteur", spec["title"])

    def test_prune_removes_chart_slide_with_no_data_or_text(self):
        deck = {
            "slides": [
                {"block": "chart_left_bullets_right", "heading": "Comparaison"},
                {
                    "block": "chart_left_bullets_right",
                    "heading": "Comparaison",
                    "bullets": ["Olea europaea"],
                },
                {"block": "title", "heading": "Plantes"},
            ]
        }
        _prune_empty_chart_slides(deck, ["chart_left_bullets_right"])
        self.assertEqual(len(deck["slides"]), 2)
        self.assertEqual(deck["slides"][0]["bullets"], ["Olea europaea"])


if __name__ == "__main__":
    unittest.main()
