"""Renderer contract tests: no placeholder copy ever reaches a slide."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Inches

import pptx_visual_assets
from pptx_generator import generate_pptx
from pptx_primitives import add_text
from pptx_visuals import (
    VISUAL_SLOT_PREFIX,
    collapse_visual_slot,
    release_visual_slot,
    reserve_visual_slot,
    track_text,
)
from template_registry import apply_design_token, select_template
from test_pptx_content_normalization import ContentNormalizationTests

__all__ = ["ContentNormalizationTests", "PlaceholderFreeDeckTests", "VisualSlotCollapseTests"]

TEMPLATE_BLOCKS = [
    "title",
    "hero_image_left",
    "chart_left_bullets_right",
    "image_grid_2x2",
    "full_width_chart",
    "stat_cards",
    "credits_sources",
]


def _deck_text(deck):
    return "\n".join(
        shape.text_frame.text
        for slide in deck.slides
        for shape in slide.shapes
        if shape.has_text_frame
    )


def _pictures(slide):
    return [s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]


def _slide(presentation):
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide.background.fill.solid()
    return slide


class PlaceholderFreeDeckTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.output_dir = self.temporary_directory.name
        self.template = apply_design_token(select_template("default deck", "pptx"))
        self.template["blocks"] = TEMPLATE_BLOCKS

    def tearDown(self):
        self.temporary_directory.cleanup()

    def _render(self, slides):
        path = generate_pptx(
            self.template,
            {"slides": slides},
            self.template,
            self.output_dir,
        )
        return Presentation(path)

    def test_missing_visuals_render_clean_text_slides(self):
        deck = self._render(
            [
                {"block": "title", "heading": "Plantes résistantes à la sécheresse"},
                {
                    "block": "hero_image_left",
                    "heading": "Résilience climatique",
                    "body": "Olea europaea tolère 1.5 L/m2/day et un sol drainé.",
                },
                {
                    "block": "chart_left_bullets_right",
                    "heading": "Critères",
                    "bullets": ["Sol drainé", "Exposition plein sud"],
                },
                {
                    "block": "image_grid_2x2",
                    "heading": "Palette",
                    "images": ["https://example.com/plant1.jpg"],
                    "captions": ["Lavandula stoechas", "Olea europaea"],
                },
                {
                    "block": "full_width_chart",
                    "heading": "Hauteurs",
                    "chart_spec": {"type": "bar", "data": {"labels": ["A"], "values": [1]}},
                },
                {
                    "block": "stat_cards",
                    "heading": "Chiffres",
                    "cards": [{"value": "30 cm", "label": "Espacement"}],
                },
                {"block": "credits_sources", "heading": "Sources"},
            ]
        )
        text = _deck_text(deck)
        self.assertNotRegex(text, r"(?i)(?:not\s+(?:provided|available)|no\s+chart\s+data)")
        # Every content slide keeps readable copy after the slot collapses.
        for index in range(1, 6):
            self.assertTrue(_deck_text_of_slide(deck, index).strip())

    def test_failing_chart_uses_the_branded_template_png(self):
        with patch.object(
            pptx_visual_assets,
            "generate_chart",
            side_effect=RuntimeError("matplotlib unavailable"),
        ):
            deck = self._render(
                [
                    {
                        "block": "full_width_chart",
                        "heading": "Hauteurs",
                        "chart_spec": {
                            "type": "bar",
                            "title": "Mature height (m)",
                            "data": {"labels": ["A"], "values": [1]},
                        },
                    }
                ]
            )
        self.assertEqual(len(_pictures(deck.slides[0])), 1)
        self.assertIn("Mature height (m)", _deck_text(deck))

    def test_neutral_template_is_used_when_brand_is_missing(self):
        neutral_only = Path(self.output_dir) / "neutral"
        neutral_only.mkdir()
        source = pptx_visual_assets.CHART_TEMPLATE_DIR / "bar_neutral.png"
        shutil.copyfile(source, neutral_only / "bar_neutral.png")
        with (
            patch.object(pptx_visual_assets, "CHART_TEMPLATE_DIR", neutral_only),
            patch.object(
                pptx_visual_assets,
                "generate_chart",
                side_effect=RuntimeError("matplotlib unavailable"),
            ),
        ):
            deck = self._render(
                [
                    {
                        "block": "full_width_chart",
                        "heading": "Hauteurs",
                        "chart_spec": {
                            "type": "bar",
                            "data": {"labels": ["A"], "values": [1]},
                        },
                    }
                ]
            )
        self.assertEqual(len(_pictures(deck.slides[0])), 1)

    def test_chart_collapses_to_text_when_no_template_exists(self):
        empty_dir = Path(self.output_dir) / "empty"
        empty_dir.mkdir()
        with (
            patch.object(pptx_visual_assets, "CHART_TEMPLATE_DIR", empty_dir),
            patch.object(
                pptx_visual_assets,
                "generate_chart",
                side_effect=RuntimeError("matplotlib unavailable"),
            ),
        ):
            deck = self._render(
                [
                    {
                        "block": "full_width_chart",
                        "heading": "Hauteurs",
                        "chart_spec": {
                            "type": "bar",
                            "unit": "m",
                            "data": {"labels": ["Olea"], "values": [10.0]},
                        },
                    }
                ]
            )
        self.assertEqual(len(_pictures(deck.slides[0])), 0)
        text = _deck_text(deck)
        self.assertIn("Olea: 10 m", text)
        self.assertNotRegex(text, r"(?i)(?:not\s+(?:provided|available)|no\s+chart\s+data)")


def _deck_text_of_slide(deck, index):
    return "\n".join(
        shape.text_frame.text
        for shape in deck.slides[index].shapes
        if shape.has_text_frame
    )


class VisualSlotCollapseTests(unittest.TestCase):
    def setUp(self):
        self.presentation = Presentation()
        self.presentation.slide_width = Inches(13.333)
        self.presentation.slide_height = Inches(7.5)

    def test_side_text_grows_by_at_least_forty_percent_width(self):
        slide = _slide(self.presentation)
        reserve_visual_slot(slide, "chart_left_bullets_right", (0.45, 1.35, 7.3, 5.3), stacked=False)
        shape = add_text(slide, "• a", (8.0, 1.8, 4.7, 4.7), 18, "#1E2327", "Calibri")
        track_text(slide, shape)
        original_width = int(shape.width)
        collapse_visual_slot(slide, "chart_left_bullets_right")
        self.assertGreaterEqual(int(shape.width), original_width * 1.40)

    def test_stacked_text_grows_by_at_least_thirty_percent_height(self):
        slide = _slide(self.presentation)
        reserve_visual_slot(slide, "full_width_chart", (1.1, 1.35, 11.1, 5.3), stacked=True)
        shape = add_text(slide, "• a", (0.8, 1.4, 11.7, 3.0), 18, "#1E2327", "Calibri")
        track_text(slide, shape)
        original_height = int(shape.height)
        collapse_visual_slot(slide, "full_width_chart")
        self.assertGreaterEqual(int(shape.height), original_height * 1.30)

    def test_slot_shape_is_removed_and_never_visible(self):
        slide = _slide(self.presentation)
        reserve_visual_slot(slide, "hero_image_left", (0.6, 1.3, 6.4, 5.3), stacked=False)
        names = [shape.name for shape in slide.shapes]
        self.assertIn(f"{VISUAL_SLOT_PREFIX}:hero_image_left", names)
        collapse_visual_slot(slide, "hero_image_left")
        names = [shape.name for shape in slide.shapes]
        self.assertNotIn(f"{VISUAL_SLOT_PREFIX}:hero_image_left", names)

    def test_release_removes_the_slot_after_a_real_visual(self):
        slide = _slide(self.presentation)
        reserve_visual_slot(slide, "map_full_width", (0.7, 1.3, 11.9, 5.2), stacked=True)
        release_visual_slot(slide, "map_full_width")
        names = [shape.name for shape in slide.shapes]
        self.assertNotIn(f"{VISUAL_SLOT_PREFIX}:map_full_width", names)


if __name__ == "__main__":
    unittest.main()
