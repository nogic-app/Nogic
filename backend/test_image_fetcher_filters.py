"""Focused tests for Wikimedia candidate filtering and relaxed retry behavior."""

from __future__ import annotations

import unittest
from contextlib import redirect_stderr
from io import StringIO
from unittest.mock import patch

from image_fetcher import (
    fetch_wikimedia_image,
)
from image_filter import (
    _filter_candidate,
    _is_explicit_target_match,
    _is_rejected_location,
    _select,
)


def _page(
    title: str,
    *,
    mime: str = "image/jpeg",
    width: int = 2000,
    height: int = 1500,
    license_name: str = "CC BY 4.0",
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
                "extmetadata": {
                    "LicenseShortName": {"value": license_name},
                    "ImageDescription": {"value": ""},
                },
            }
        ],
    }


class ImageFetcherFilterTests(unittest.TestCase):
    def test_prefers_explicit_target_and_allows_architectural_style_terms(self):
        payload = {
            "query": {
                "pages": {
                    "1": _page("File:Athens French colonial courtyard.jpg"),
                    "2": _page("File:French colonial courtyard.jpg", index=2),
                    "3": _page("File:Casablanca courtyard.jpg", index=3),
                }
            }
        }
        selected, reason = _select(payload, "Casablanca")
        self.assertEqual(reason, "")
        self.assertEqual(selected["title"], "File:Casablanca courtyard.jpg")
        self.assertFalse(_is_rejected_location("French colonial garden", "Casablanca"))

    def test_location_matching_only_rejects_a_different_named_city(self):
        self.assertTrue(
            _is_explicit_target_match("Garden in Casablanca", "Casablanca")
        )
        self.assertFalse(
            _is_explicit_target_match(
                "Rhodanthemum 'Casablanca' flower", "Casablanca"
            )
        )
        self.assertTrue(
            _is_explicit_target_match("حديقة في الدار البيضاء", "Casablanca")
        )
        self.assertFalse(
            _is_explicit_target_match("French colonial garden", "Casablanca")
        )
        self.assertFalse(_is_rejected_location("French colonial garden", "Casablanca"))
        self.assertTrue(_is_rejected_location("A garden in Paris", "Casablanca"))
        self.assertFalse(_is_rejected_location("Garden in Paris", "Paris"))

    def test_candidate_rejections_are_logged_with_their_reasons(self):
        candidates = [
            _page("File:SVG image.jpg", mime="image/svg+xml"),
            _page("File:Small garden.jpg", width=400, height=300),
            _page("File:GFDL garden.jpg", license_name="GFDL"),
            _page("File:Paris park.jpg"),
            _page("File:Garden map.jpg"),
            _page("File:French colonial garden.jpg"),
        ]
        output = StringIO()
        with redirect_stderr(output):
            for candidate in candidates:
                _filter_candidate(candidate, "Casablanca")
        log = output.getvalue()
        for reason in (
            "bad mime: image/svg+xml",
            "too small: 400x300",
            "bad license: GFDL",
            "rejected location",
            "bad keyword",
            "✓ File:French colonial garden.jpg — CC BY 4.0",
        ):
            self.assertIn(reason, log)

    def test_relaxed_selection_lowers_dimensions_skips_location_but_keeps_license(self):
        payload = {
            "query": {
                "pages": {
                    "1": _page("File:Paris garden.jpg", width=700, height=500),
                    "2": _page(
                        "File:Paris GFDL garden.jpg",
                        width=700,
                        height=500,
                        license_name="GFDL",
                        index=2,
                    ),
                }
            }
        }
        selected, reason = _select(payload, "Casablanca", relaxed=True)
        self.assertEqual(reason, "")
        self.assertEqual(selected["title"], "File:Paris garden.jpg")

    def test_fetch_retries_relaxed_filters_after_a_strict_miss(self):
        result = {"path": "C:/cache/photo.jpg", "attribution": {}}
        output = StringIO()
        with (
            patch("image_fetcher._fetch_strict", return_value=None),
            patch("image_fetcher._fetch_relaxed", return_value=result) as relaxed,
            redirect_stderr(output),
        ):
            actual = fetch_wikimedia_image("casablanca garden", {}, "Casablanca")
        self.assertEqual(actual, result)
        relaxed.assert_called_once_with("casablanca garden", {}, "Casablanca")
        self.assertIn("retrying with relaxed filters", output.getvalue())


if __name__ == "__main__":
    unittest.main()
