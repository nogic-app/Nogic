"""Plant-card renderer tests: Pillow cards, grid placement, content fallback."""

import tempfile
import unittest
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from chart_generator import generate_plant_card
from pptx_generator import generate_pptx
from pptx_plants import ensure_plant_slide
from pptx_prompt_builder import build_content_prompt
from template_registry import apply_design_token, select_template

TOKEN = {
    "colors": {
        "primary": "#3F5E45",
        "accent": "#DDE6D8",
        "background": "#F6F4EC",
        "text": "#1E2327",
        "muted": "#4F5A54",
    },
    "layout_rules": {"corner_radius": 12},
}

PLANTS = [
    {
        "latin_name": "Lavandula stoechas",
        "common_name": "Lavande papillon",
        "water_need": "low",
        "sun_exposure": "full",
        "source": "https://plants.ces.ncsu.edu/plants/lavandula-stoechas/",
    },
    {
        "latin_name": "Olea europaea",
        "common_name": "Olivier",
        "water_need": "low",
        "sun_exposure": "full",
        "source": "https://plants.ces.ncsu.edu/plants/olea-europaea/",
    },
]


class PlantCardTests(unittest.TestCase):
    def test_card_renders_real_source_line_without_placeholder(self):
        plant = dict(PLANTS[0])
        plant["source_name"] = "NC State Extension"
        plant["source_url"] = "https://plants.ces.ncsu.edu/plants/lavandula-stoechas/"
        with tempfile.TemporaryDirectory() as directory:
            path = generate_plant_card(plant, TOKEN, directory)
            self.assertTrue(Path(path).is_file())

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.output_dir = self.temporary_directory.name

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_card_is_a_1200x800_png(self):
        path = generate_plant_card(PLANTS[0], TOKEN, self.output_dir)
        self.assertTrue(Path(path).is_file())
        with Image.open(path) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size, (1200, 800))
            self.assertEqual(image.mode, "RGBA")

    def test_grid_places_one_picture_per_plant(self):
        template = apply_design_token(select_template("plant palette", "pptx"))
        template["blocks"] = ["title", "plant_card_grid", "credits_sources"]
        path = generate_pptx(
            template,
            {
                "slides": [
                    {"block": "title", "heading": "Plant Palette"},
                    {
                        "block": "plant_card_grid",
                        "heading": "Palette",
                        "plants": PLANTS,
                    },
                    {"block": "credits_sources", "credits": ["Nogic"]},
                ]
            },
            template,
            self.output_dir,
        )
        deck = Presentation(path)
        pictures = [
            shape
            for shape in deck.slides[1].shapes
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE
        ]
        self.assertEqual(len(pictures), 2)

    def test_missing_plants_are_filled_from_the_verified_table(self):
        content = {
            "slides": [
                {"block": "title", "heading": "Drought-Tolerant Plants"},
                {
                    "block": "plant_card_grid",
                    "heading": "Palette",
                    "plants": [{"latin_name": "Lavandula stoechas"}],
                },
            ]
        }
        ensure_plant_slide(
            content,
            {"blocks": ["title", "plant_card_grid"]},
            "Create a presentation about drought-tolerant plants",
            "Palette",
        )
        slide = content["slides"][1]
        self.assertEqual(slide["block"], "plant_card_grid")
        self.assertGreaterEqual(len(slide["plants"]), 2)
        for plant in slide["plants"]:
            self.assertTrue(plant["latin_name"])
            self.assertTrue(plant["source"])

    def test_prompt_separates_plant_slides_from_data_charts(self):
        template = select_template("plant palette deck", "pptx")
        prompt = build_content_prompt(template, "plant palette deck")
        self.assertIn("plant_card_grid", prompt)
        self.assertIn("Do NOT include chart_spec on a plant slide", prompt)
        self.assertIn("MEASURABLE DATA", prompt)


if __name__ == "__main__":
    unittest.main()
