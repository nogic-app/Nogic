"""Offline tests for the Wikimedia image chain and procedural fallback."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dispatch_chat import handle_chat
from image_fetcher import (
    extract_short_credit,
    extract_target_location,
    fetch_attribution_from_url,
    fetch_wikimedia_image,
)
from image_filter import _license_ok, _search_terms, _select, _title_ok
from pillow_images import generate_abstract_background, generate_plant_silhouette
from pptx_skill import (
    _attach_slide_images,
    _ensure_hero_bodies,
    _merge_image_credits,
    dedupe_credits,
    validate_query_location,
)


def _page(
    title: str,
    *,
    mime: str = "image/jpeg",
    width: int = 2000,
    height: int = 1500,
    license_name: str = "CC BY 4.0",
    description: str = "",
    index: int = 1,
) -> dict:
    return {
        "title": title,
        "index": index,
        "imageinfo": [
            {
                "mime": mime,
                "width": width,
                "height": height,
                "url": "https://upload.wikimedia.org/example.jpg",
                "descriptionurl": "https://commons.wikimedia.org/wiki/File:Example.jpg",
                "extmetadata": {
                    "LicenseShortName": {"value": license_name},
                    "ImageDescription": {"value": description},
                },
            }
        ],
    }


class ImageFilterTests(unittest.TestCase):
    def test_short_credit_extracts_person_name(self):
        raw = "This Photo was taken by Timothy A. Gonsalves. Feel free to use"
        self.assertEqual(extract_short_credit(raw), "Timothy A. Gonsalves")

    def test_dedupe_credits_normalizes_title_typos(self):
        credits = [
            '"Massa River" by Morocco',
            '"Massa River" by Morroco',
            '"Agadir Coast" by Morocco',
        ]
        deduplicated = dedupe_credits(credits)
        self.assertEqual(len(deduplicated), 2)

    def test_accepts_free_licenses_only(self):
        for name in ("CC0", "Public domain", "CC BY 2.0", "CC BY-SA 4.0"):
            self.assertTrue(_license_ok(name), name)
        for name in ("GFDL", "Fair use", "CC BY-SA 1.0", "All rights reserved"):
            self.assertFalse(_license_ok(name), name)

    def test_rejects_map_and_sign_titles_but_not_design(self):
        self.assertFalse(_title_ok("File:Site map of Rabat.jpg"))
        self.assertFalse(_title_ok("File:Garden sign.jpg"))
        self.assertTrue(_title_ok("File:Garden design.jpg"))
        self.assertTrue(_title_ok("File:Olea europaea.jpg"))

    def test_selects_first_result_passing_every_filter(self):
        payload = {
            "query": {
                "pages": {
                    "1": _page("File:Site map.jpg", index=1),
                    "2": _page("File:Plant.svg", mime="image/svg+xml", index=2),
                    "3": _page("File:Small photo.jpg", width=400, height=300, index=3),
                    "4": _page("File:GFDL plant.jpg", license_name="GFDL", index=4),
                    "5": _page("File:Information board.jpg", description="information board", index=5),
                    "6": _page("File:Olea europaea.jpg", index=6),
                }
            }
        }
        page, reason = _select(payload)
        self.assertEqual(reason, "")
        self.assertIsNotNone(page)
        self.assertEqual(page["title"], "File:Olea europaea.jpg")

    def test_select_reports_no_results_and_filtered_out(self):
        self.assertEqual(_select({}), (None, "no results"))
        payload = {"query": {"pages": {"1": _page("File:Logo.png", mime="image/png")}}}
        self.assertEqual(_select(payload), (None, "all results filtered out"))

    def test_search_terms_dedupe_suffix_and_cap_at_three(self):
        token = {"design": {"image_style": {"search_suffix": "mediterranean garden"}}}
        self.assertEqual(
            _search_terms("drought tolerant garden mediterranean", token),
            "drought tolerant garden",
        )
        self.assertEqual(
            _search_terms("olea europaea tree", token), "olea europaea tree"
        )
        self.assertEqual(_search_terms("rosemary", token), "rosemary mediterranean garden")

    def test_extracts_supported_location_without_partial_matches(self):
        self.assertEqual(
            extract_target_location(
                "Make a landscape presentation about Casablanca, Morocco"
            ),
            "Casablanca",
        )
        self.assertEqual(extract_target_location("Landscape in Morocco"), "Morocco")
        self.assertIsNone(extract_target_location("professional landscape design"))

    def test_search_terms_preserve_the_target_location(self):
        self.assertEqual(
            _search_terms("landscape garden nature photo", {}, "Casablanca"),
            "landscape casablanca morocco",
        )

    def test_query_location_validator_replaces_wrong_city_and_adds_target(self):
        content = {
            "slides": [
                {"block": "hero_image_left", "image_query": "rabat garden landscape"},
                {"block": "hero_image_right", "image_query": "paris courtyard garden"},
            ]
        }
        validate_query_location(content, "Casablanca")
        for slide in content["slides"]:
            self.assertIn("casablanca", slide["image_query"])
            self.assertNotIn("rabat", slide["image_query"])
            self.assertNotIn("paris", slide["image_query"])

    def test_missing_hero_body_uses_supervisor_and_strips_preamble(self):
        class FakeOllama:
            @staticmethod
            def chat(**kwargs):
                return {
                    "message": {
                        "content": "Sure! Deux phrases précises sur les jardins."
                    }
                }

        content = {
            "slides": [{"block": "hero_image_left", "heading": "Jardins urbains"}]
        }
        _ensure_hero_bodies(content, "supervisor", FakeOllama, "fr", "Casablanca")
        self.assertEqual(
            content["slides"][0]["body"],
            "Deux phrases précises sur les jardins.",
        )

    def test_hero_body_fallback_is_used_only_after_supervisor_failure(self):
        class FailedOllama:
            @staticmethod
            def chat(**kwargs):
                raise RuntimeError("model unavailable")

        content = {
            "slides": [{"block": "hero_image_left", "heading": "Jardins urbains"}]
        }
        _ensure_hero_bodies(content, "supervisor", FailedOllama, "fr", "Casablanca")
        self.assertEqual(
            content["slides"][0]["body"],
            "Découvrez jardins urbains à Casablanca.",
        )

    def test_empty_query_returns_none_without_network(self):
        self.assertIsNone(fetch_wikimedia_image("   ", {}))

    def test_scout_rejection_is_reported_separately_from_no_candidates(self):
        status = {}
        candidate = _page("File:Some garden.jpg")
        with (
            patch("image_fetcher._search_wikimedia", return_value=[candidate]),
            patch("image_fetcher._download_image", return_value="C:/cache/photo.jpg"),
            patch("image_fetcher.validate_image_relevance", return_value=0.2),
            patch("image_fetcher.time.sleep"),
        ):
            result = fetch_wikimedia_image(
                "moon garden imaginary",
                {},
                slide_context={"heading": "Moon garden", "body": ""},
                scout_model="scout",
                result_status=status,
            )
        self.assertIsNone(result)
        self.assertEqual(status["reason"], "scout_rejected")


class ProceduralImageTests(unittest.TestCase):
    def test_plant_silhouette_is_a_real_png(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as directory:
            path = generate_plant_silhouette("Olea europaea", {}, directory)
            self.assertTrue(Path(path).is_file())
            with Image.open(path) as image:
                self.assertEqual(image.size, (1200, 800))
                self.assertEqual(image.format, "PNG")

    def test_abstract_background_is_a_real_png(self):
        from PIL import Image

        token = {"design": {"id": "terracotta_warm", "colors": {}}}
        with tempfile.TemporaryDirectory() as directory:
            path = generate_abstract_background(token, directory)
            self.assertTrue(Path(path).is_file())
            with Image.open(path) as image:
                self.assertEqual(image.size, (1600, 1200))
                self.assertEqual(image.format, "PNG")


class ImageAttachmentTests(unittest.TestCase):
    def test_interactive_image_wait_times_out_to_procedural_fallback(self):
        class TimeoutEvent:
            timeout = None

            def wait(self, timeout):
                self.timeout = timeout
                return False

        content = {
            "slides": [
                {
                    "block": "hero_image_left",
                    "heading": "Moon garden",
                    "image_query": "moon garden imaginary",
                }
            ]
        }
        pause_event = TimeoutEvent()
        events = []
        capabilities = {
            "capabilities": {"scout_image_validation": False},
            "workers": {"scout": {"model": None}},
        }
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch("image_fetcher.has_internet", return_value=True),
                patch("image_fetcher.fetch_wikimedia_image", return_value=None),
                patch("model_capabilities.get_overall_tier", return_value=capabilities),
                patch("pptx_skill.threading.Event", return_value=pause_event),
            ):
                credits, procedural = _attach_slide_images(
                    content,
                    {},
                    directory,
                    lambda message: None,
                    emit_event=events.append,
                    req_id="timeout-generation",
                    interactive=True,
                )
            self.assertTrue(Path(content["slides"][0]["image_path"]).is_file())
        self.assertEqual(pause_event.timeout, 300)
        self.assertEqual(credits, [])
        self.assertEqual(procedural, 1)
        self.assertTrue(
            any(event.get("type") == "pptx_image_required" for event in events)
        )

    def test_interactive_miss_waits_for_and_uses_user_image(self):
        content = {
            "slides": [
                {
                    "block": "hero_image_left",
                    "heading": "Moon garden",
                    "body": "An imaginary garden on the moon.",
                    "image_query": "moon garden imaginary",
                }
            ]
        }
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "garden.jpg"
            source.write_bytes(b"test image")
            cache = Path(directory) / "cache"
            events = []
            responses = []

            def emit(payload):
                events.append(payload)
                if payload.get("type") == "pptx_image_required":
                    handled = handle_chat(
                        "respond_pptx_image",
                        {
                            "id": "image-response",
                            "generation_id": payload["generation_id"],
                            "response": "attach",
                            "image_path": str(source),
                            "source_url": "https://example.com/my-garden.jpg",
                        },
                        responses.append,
                    )
                    self.assertTrue(handled)

            capabilities = {
                "capabilities": {"scout_image_validation": False},
                "workers": {"scout": {"model": None}},
            }
            with (
                patch("image_fetcher.has_internet", return_value=True),
                patch("image_fetcher.fetch_wikimedia_image", return_value=None),
                patch("image_fetcher._cache_dir", return_value=cache),
                patch("model_capabilities.get_overall_tier", return_value=capabilities),
                patch(
                    "pptx_skill.generate_image_description",
                    return_value="a moon garden",
                ),
            ):
                credits, procedural = _attach_slide_images(
                    content,
                    {},
                    directory,
                    lambda message: None,
                    supervisor="test-model",
                    ollama=object(),
                    emit_event=emit,
                    req_id="generation-123",
                    interactive=True,
                )

            slide = content["slides"][0]
            self.assertTrue(Path(slide["image_path"]).is_file())
            self.assertIn("user_supplied", slide["image_path"])
            self.assertEqual(slide["image_attribution"]["author"], "User-supplied")
            self.assertEqual(slide["image_attribution"]["source_url"], "https://example.com/my-garden.jpg")
            self.assertEqual(credits, [slide["image_attribution"]])
            self.assertEqual(procedural, 0)
            request = next(
                event for event in events if event["type"] == "pptx_image_required"
            )
            self.assertEqual(request["generation_id"], "generation-123")
            self.assertEqual(request["reason"], "no_candidates")
            self.assertEqual(
                responses[0],
                {
                    "type": "response",
                    "id": "image-response",
                    "data": {"success": True},
                },
            )

    def test_user_image_attribution_accepts_optional_source_url(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "photo.webp"
            source.write_bytes(b"test image")
            cache = Path(directory) / "cache"
            with patch("image_fetcher._cache_dir", return_value=cache):
                result = fetch_attribution_from_url("", str(source))
            self.assertTrue(Path(result["path"]).is_file())
            self.assertEqual(result["attribution"]["title"], "photo.webp")
            self.assertEqual(
                result["attribution"]["license"], "Unknown — user confirmed"
            )

    def test_wikimedia_source_url_uses_extmetadata(self):
        class FakeResponse:
            @staticmethod
            def raise_for_status():
                return None

            @staticmethod
            def json():
                return {
                    "query": {
                        "pages": {
                            "1": {
                                "title": "File:Moon garden.jpg",
                                "imageinfo": [
                                    {
                                        "descriptionurl": (
                                            "https://commons.wikimedia.org/wiki/"
                                            "File:Moon_garden.jpg"
                                        ),
                                        "extmetadata": {
                                            "ObjectName": {"value": "Moon garden"},
                                            "Artist": {"value": "A. Photographer"},
                                            "LicenseShortName": {"value": "CC BY 4.0"},
                                            "LicenseUrl": {
                                                "value": (
                                                    "https://creativecommons.org/"
                                                    "licenses/by/4.0/"
                                                )
                                            },
                                        },
                                    }
                                ],
                            }
                        }
                    }
                }

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "moon.jpg"
            source.write_bytes(b"test image")
            with (
                patch(
                    "image_fetcher._cache_dir",
                    return_value=Path(directory) / "cache",
                ),
                patch("image_fetcher.httpx.get", return_value=FakeResponse()),
            ):
                result = fetch_attribution_from_url(
                    "https://commons.wikimedia.org/wiki/File:Moon_garden.jpg",
                    str(source),
                )
        self.assertEqual(result["attribution"]["title"], "Moon garden")
        self.assertEqual(result["attribution"]["author"], "A. Photographer")
        self.assertEqual(result["attribution"]["license"], "CC BY 4.0")

    def test_online_fetch_stores_path_and_attribution(self):
        content = {
            "slides": [
                {
                    "block": "hero_image_left",
                    "heading": "Résilience",
                    "image_query": "olea europaea tree",
                }
            ]
        }
        attribution = {
            "title": "Olea europaea",
            "author": "Jane Doe",
            "license": "CC BY 4.0",
            "source_name": "Wikimedia Commons",
        }
        with (
            patch("image_fetcher.has_internet", return_value=True),
            patch(
                "image_fetcher.fetch_wikimedia_image",
                return_value={"path": "C:/cache/abc.jpg", "attribution": attribution},
            ),
        ):
            credits, procedural = _attach_slide_images(
                content, {}, "unused", lambda message: None
            )
        slide = content["slides"][0]
        self.assertEqual(slide["image"], "C:/cache/abc.jpg")
        self.assertEqual(slide["image_path"], "C:/cache/abc.jpg")
        self.assertEqual(slide["image_attribution"], attribution)
        self.assertIn("Jane Doe", slide["image_credit"])
        self.assertEqual(credits, [attribution])
        self.assertEqual(procedural, 0)

    def test_offline_fetch_uses_a_plant_silhouette(self):
        from PIL import Image

        content = {
            "slides": [
                {
                    "block": "hero_image_left",
                    "heading": "Olea europaea",
                    "image_query": "olive tree",
                }
            ]
        }
        with tempfile.TemporaryDirectory() as directory:
            with patch("image_fetcher.has_internet", return_value=False):
                credits, procedural = _attach_slide_images(
                    content, {}, directory, lambda message: None
                )
            self.assertEqual(credits, [])
            self.assertEqual(procedural, 1)
            with Image.open(content["slides"][0]["image"]) as image:
                self.assertEqual(image.size, (1200, 800))


class ImageCreditsTests(unittest.TestCase):
    def test_credits_merge_without_overwriting_sources(self):
        content = {
            "slides": [
                {"block": "credits_sources", "credits": ["Plant library"]},
            ]
        }
        attribution = {
            "title": "Olea europaea",
            "author": "Jane Doe",
            "license": "CC BY 4.0",
            "source_name": "Wikimedia Commons",
        }
        _merge_image_credits(content, [attribution], 1)
        slide = content["slides"][0]
        self.assertEqual(slide["credits"], ["Plant library"])
        self.assertEqual(len(slide["image_credits"]), 2)
        self.assertIn("Jane Doe", slide["image_credits"][0])
        self.assertIn("Procedural visuals", slide["image_credits"][1])

    def test_all_procedural_note_is_added(self):
        content = {"slides": [{"block": "credits_sources", "credits": ["Source"]}]}
        _merge_image_credits(content, [], 2)
        self.assertEqual(
            content["slides"][0]["image_credits"],
            ["All visuals generated procedurally by Nogic. No external images used."],
        )


if __name__ == "__main__":
    unittest.main()
