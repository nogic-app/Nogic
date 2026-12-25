import unittest
from unittest.mock import Mock, patch

from site_search import _is_relevant_result, search_location


class LocationRelevanceTests(unittest.TestCase):
    def test_accepts_query_terms_separated_by_location_hierarchy(self):
        display_name = (
            "Casablanca, Pachalik de Casablanca, Prefecture of Casablanca, "
            "Casablanca-Settat, Morocco"
        )
        self.assertTrue(
            _is_relevant_result("Casablanca, Morocco", display_name)
        )

    def test_rejects_a_result_missing_a_queried_region(self):
        self.assertFalse(
            _is_relevant_result(
                "Paris, Texas",
                "Paris, Ile-de-France, France",
            )
        )

    def test_search_location_accepts_english_country_after_admin_areas(self):
        response = Mock()
        response.json.return_value = [{
            "display_name": (
                "Casablanca, Pachalik de Casablanca, "
                "Prefecture of Casablanca, Casablanca-Settat, Morocco"
            ),
            "lat": "33.5945144",
            "lon": "-7.6200284",
        }]
        with patch("site_search.httpx.get", return_value=response) as get:
            result = search_location("Casablanca, Morocco")

        self.assertEqual(result["lat"], 33.5945144)
        self.assertEqual(result["lon"], -7.6200284)
        self.assertEqual(
            get.call_args.kwargs["headers"]["Accept-Language"], "en"
        )


if __name__ == "__main__":
    unittest.main()
