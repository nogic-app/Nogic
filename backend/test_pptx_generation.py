import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from pptx import Presentation

from ai_skills import generate_pptx_skill
from chart_generator import (
    generate_chart,
    generate_mood_board,
    generate_stat_cards,
)
from pptx_prompt_builder import build_content_prompt
from pptx_skill import force_hero_blocks
from template_registry import select_template
from test_pptx_chart_grounding import ChartGroundingTests

__all__ = ["ChartGeneratorTests", "ChartGroundingTests"]


class ChartGeneratorTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.output_dir = self.temporary_directory.name
        self.token = {
            "colors": {
                "primary": "#3F5E45",
                "accent": "#DDE6D8",
                "background": "#F6F4EC",
            },
            "layout_rules": {"corner_radius": 12},
        }

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_renders_every_supported_chart_type(self):
        for chart_type in ("bar", "line", "pie", "scatter", "area"):
            with self.subTest(chart_type=chart_type):
                path = generate_chart(
                    {
                        "type": chart_type,
                        "title": "Sample data",
                        "data": {
                            "labels": ["A", "B", "C"],
                            "values": [2, 4, 3],
                            "x": [1, 2, 3],
                            "y": [2, 4, 3],
                        },
                    },
                    self.token,
                    self.output_dir,
                )
                self.assertTrue(Path(path).is_file())
                with Image.open(path) as image:
                    self.assertEqual(image.format, "PNG")

    def test_mood_board_and_stat_cards_save_images(self):
        source = generate_chart(
            {
                "type": "bar",
                "data": {"labels": ["A"], "values": [1]},
            },
            self.token,
            self.output_dir,
        )
        board = generate_mood_board([source] * 5, self.token, self.output_dir)
        cards = generate_stat_cards(
            [
                {"value": "72%", "label": "Canopy cover"},
                {"value": "1.2M", "label": "Annual savings"},
            ],
            self.token,
            self.output_dir,
        )
        self.assertTrue(Path(board).is_file())
        self.assertTrue(Path(cards).is_file())

    def test_rejects_unknown_chart_type(self):
        with self.assertRaisesRegex(ValueError, "Unsupported chart type"):
            generate_chart({"type": "radar", "data": {}}, self.token, self.output_dir)

    def test_image_request_rewrites_two_non_title_slides_as_heroes(self):
        content = {
            "slides": [
                {"block": "title", "heading": "Rabat"},
                {"block": "hero_image_full_bleed_overlay", "heading": "Jardins"},
                {"block": "two_column_text", "heading": "Jardins historiques"},
                {"block": "credits_sources", "heading": "Sources"},
            ]
        }

        force_hero_blocks(content, "make a presentation with images")

        slides = content["slides"]
        heroes = [slide for slide in slides if "hero_image" in slide["block"]]
        directional_heroes = [
            slide
            for slide in heroes
            if slide["block"] in {"hero_image_left", "hero_image_right"}
        ]
        self.assertEqual(len(directional_heroes), 2)
        self.assertEqual(slides[0]["block"], "title")
        self.assertEqual(slides[-1]["block"], "credits_sources")
        for hero in heroes:
            self.assertRegex(hero["image_query"], r"^[a-z ]{3,}$")
            self.assertGreaterEqual(len(hero["image_query"].split()), 3)
            self.assertLessEqual(len(hero["image_query"].split()), 5)

    def test_image_forcing_does_not_change_non_image_requests(self):
        content = {"slides": [{"block": "two_column_text", "heading": "Overview"}]}
        force_hero_blocks(content, "make a presentation about Rabat")
        self.assertEqual(content["slides"][0]["block"], "two_column_text")

    def test_pptx_skill_routes_supervisor_content_architect_chart_judge(self):
        template = select_template("client pitch deck", "pptx")
        prompt = build_content_prompt(template, "client pitch deck")
        for block_id in template["blocks"]:
            self.assertIn(block_id, prompt)
        self.assertIn('"slots"', prompt)
        content_response = {
            "message": {
                "content": json.dumps(
                    {
                        "slides": [
                            {
                                "block": "title",
                                "heading": "Client Pitch",
                                "subheading": "Project",
                            },
                            {
                                "block": "hero_image_left",
                                "heading": "Urban Garden",
                                "body": (
                                    "A planted courtyard balances shade and "
                                    "sunlight with layered native planting."
                                ),
                                "image_query": "urban garden courtyard",
                            },
                        ]
                    }
                )
            }
        }
        chart_response = {
            "message": {
                "content": json.dumps(
                    {
                        "type": "bar",
                        "title": "Budget split",
                        "data": {"labels": ["Design", "Build"], "values": [40, 60]},
                    }
                )
            }
        }
        judge_response = {"message": {"content": '{"valid": true, "issues": []}'}}
        chat_models: list[str] = []
        worker_events: list[dict] = []

        def fake_chat(**kwargs):
            model = kwargs["model"]
            chat_models.append(model)
            if model == "judge-model":
                return judge_response
            if model == "architect":
                return chart_response
            return content_response

        with (
            patch(
                "db.get_settings",
                return_value={
                    "activeModel": "supervisor",
                    "worker_judge_model": "judge-model",
                },
            ),
            patch("pptx_chart_grounder.resolve_architect_model", return_value="architect") as route,
            patch("ollama.chat", side_effect=fake_chat),
            patch("image_fetcher.has_internet", return_value=False),
        ):
            result = generate_pptx_skill(
                "client pitch deck",
                [],
                output_dir=self.output_dir,
                emit_event=worker_events.append,
                req_id="pptx-test",
            )
        # Content comes from the Supervisor, chart code from the Architect,
        # and the Judge validates the final content.
        self.assertEqual(chat_models[0], "supervisor")
        self.assertIn("architect", chat_models)
        self.assertIn("judge-model", chat_models)
        route.assert_called_once_with("supervisor")
        steps = [
            (event["worker"], event["action"])
            for event in worker_events
            if event.get("type") == "worker_step"
        ]
        self.assertIn(("Supervisor", "Drafting 2 slides..."), steps)
        self.assertIn(("Scout", "Fetching 1 image..."), steps)
        self.assertIn(("Judge", "Validating deck..."), steps)
        self.assertIn(("Supervisor", "Assembling PPTX file..."), steps)
        self.assertIn(("Supervisor", "Deck ready."), steps)
        self.assertLess(
            steps.index(("Scout", "Fetching 1 image...")),
            steps.index(("Judge", "Validating deck...")),
        )
        self.assertEqual(result["template_id"], "pptx_client_pitch")
        self.assertTrue(Path(result["file_path"]).is_file())

    def test_judge_feedback_triggers_single_content_retry(self):
        content_response = {
            "message": {
                "content": (
                    '{"slides":[{"block":"title","heading":"Client Pitch",'
                    '"subheading":"Project"}]}'
                )
            }
        }
        chart_response = {
            "message": {
                "content": json.dumps(
                    {
                        "type": "bar",
                        "title": "Budget split",
                        "data": {"labels": ["Design", "Build"], "values": [40, 60]},
                    }
                )
            }
        }
        judge_fail = {
            "message": {
                "content": '{"valid": false, "issues": ["Missing plant name"]}'
            }
        }
        calls: list[dict] = []

        def fake_chat(**kwargs):
            calls.append(kwargs)
            model = kwargs["model"]
            if model == "architect":
                return chart_response
            if model == "judge-model":
                return judge_fail
            return content_response

        with (
            patch(
                "db.get_settings",
                return_value={
                    "activeModel": "supervisor",
                    "worker_judge_model": "judge-model",
                },
            ),
            patch("pptx_chart_grounder.resolve_architect_model", return_value="architect"),
            patch("ollama.chat", side_effect=fake_chat),
        ):
            result = generate_pptx_skill(
                "client pitch deck",
                [],
                output_dir=self.output_dir,
            )
        supervisor_calls = [c for c in calls if c["model"] == "supervisor"]
        judge_calls = [c for c in calls if c["model"] == "judge-model"]
        # One judge review, then exactly one content retry carrying its issues.
        self.assertEqual(len(judge_calls), 1)
        self.assertEqual(len(supervisor_calls), 2)
        retry_system = supervisor_calls[1]["messages"][0]["content"]
        self.assertIn("Missing plant name", retry_system)
        self.assertTrue(Path(result["file_path"]).is_file())

    def test_plant_deck_renders_without_image_assets(self):
        slides = [
            {"block": "title", "heading": "Drought-Tolerant Plants"},
            {
                "block": "image_grid_2x2",
                "heading": "Plant Palette",
                "images": ["https://example.com/plant1.jpg"],
            },
            {
                "block": "image_grid_3x2",
                "heading": "Species",
                "images": ["https://example.com/plant2.jpg"],
            },
            {
                "block": "hero_image_left",
                "heading": "Water Strategy",
                "image": "https://example.com/landscape.jpg",
            },
            {"block": "credits_sources", "heading": "Sources"},
        ]
        response = {
            "message": {"content": json.dumps({"slides": slides})},
        }
        with (
            patch("db.get_settings", return_value={"activeModel": "supervisor"}),
            patch("pptx_chart_grounder.resolve_architect_model", return_value="architect"),
            patch("ollama.chat", return_value=response),
        ):
            result = generate_pptx_skill(
                "Create a 5-slide presentation about drought-tolerant plants",
                [
                    {"role": "user", "content": "The project is in a dry climate."},
                    {
                        "role": "user",
                        "content": "Create a 5-slide presentation about drought-tolerant plants",
                    },
                ],
                output_dir=self.output_dir,
            )

        self.assertEqual(result["template_id"], "pptx_plant_palette")
        deck = Presentation(result["file_path"])
        self.assertEqual(len(deck.slides), 5)


if __name__ == "__main__":
    unittest.main()
