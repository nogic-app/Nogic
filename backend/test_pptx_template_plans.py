import unittest

from pptx_template_plans import (
    PPTX_TEMPLATE_PLANS,
    order_slides,
    template_block_plan,
)
from template_registry import select_template


def _slide(block: str) -> dict:
    return {"block": block, "heading": block}


class TemplatePlanTests(unittest.TestCase):
    def _template(self, query: str) -> dict:
        return select_template(query, "pptx")

    def test_plans_only_reference_registered_template_blocks(self):
        queries = {
            "pptx_default_deck": "Create a default deck",
            "pptx_client_pitch": "Create a client pitch",
            "pptx_site_analysis_deck": "Create a site analysis deck",
            "pptx_plant_palette": "Create a plant palette deck",
            "pptx_maintenance_plan": "Create a maintenance plan deck",
        }
        for template_id, query in queries.items():
            with self.subTest(template=template_id):
                template = self._template(query)
                self.assertEqual(template["id"], template_id)
                plan = template_block_plan(template)
                self.assertEqual(plan, PPTX_TEMPLATE_PLANS[template_id])
                self.assertTrue(set(plan).issubset(template["blocks"]))
                self.assertEqual(plan[0], "title")
                self.assertEqual(plan[-1], "credits_sources")

    def test_order_keeps_title_first_credits_last_and_follows_plan(self):
        slides = [
            _slide("credits_sources"),
            _slide("stat_cards"),
            _slide("two_column_text"),
            _slide("title"),
        ]
        plan = list(PPTX_TEMPLATE_PLANS["pptx_client_pitch"])
        order_slides(slides, plan)
        blocks = [slide["block"] for slide in slides]
        self.assertEqual(blocks[0], "title")
        self.assertEqual(blocks[-1], "credits_sources")
        self.assertLess(blocks.index("two_column_text"), blocks.index("stat_cards"))

    def test_five_named_templates_sequence_the_same_slides_differently(self):
        slides = [
            _slide("title"),
            _slide("stat_cards"),
            _slide("two_column_text"),
            _slide("plant_card_grid"),
            _slide("section_divider"),
            _slide("credits_sources"),
        ]
        sequences = {}
        for template_id in PPTX_TEMPLATE_PLANS:
            copy = [dict(slide) for slide in slides]
            order_slides(copy, PPTX_TEMPLATE_PLANS[template_id])
            sequences[template_id] = tuple(slide["block"] for slide in copy)
        self.assertEqual(len(set(sequences.values())), len(sequences))
        self.assertEqual(
            sequences["pptx_client_pitch"][1],
            "section_divider",
        )
        self.assertEqual(
            sequences["pptx_plant_palette"][1],
            "plant_card_grid",
        )

    def test_unknown_blocks_keep_relative_order_after_planned_blocks(self):
        slides = [
            _slide("title"),
            _slide("mystery_a"),
            _slide("two_column_text"),
            _slide("mystery_b"),
            _slide("credits_sources"),
        ]
        order_slides(slides, list(PPTX_TEMPLATE_PLANS["pptx_default_deck"]))
        blocks = [slide["block"] for slide in slides]
        self.assertLess(blocks.index("two_column_text"), blocks.index("mystery_a"))
        self.assertLess(blocks.index("mystery_a"), blocks.index("mystery_b"))


if __name__ == "__main__":
    unittest.main()
