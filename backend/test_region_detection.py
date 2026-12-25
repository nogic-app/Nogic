"""Unit tests for region_detection. No network, no OS dependency (all mocked)."""
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch


class TestDetectRegion(unittest.TestCase):
    def _detect(self, tz: str, loc: str):
        with patch("backend.region_detection._get_tz_zone", return_value=tz), \
             patch("backend.region_detection._get_locale_country", return_value=loc):
            from backend.region_detection import detect_region
            return detect_region()

    def test_match(self):
        result = self._detect("Asia/Tokyo", "JP")
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["region"], "JP")
        self.assertEqual(result["suggested_city"], "Tokyo")
        self.assertEqual(result["alternate_region"], "")

    def test_conflict(self):
        result = self._detect("Asia/Tokyo", "US")
        self.assertEqual(result["status"], "conflict")
        self.assertEqual(result["region"], "JP")
        self.assertEqual(result["alternate_region"], "US")

    def test_timezone_only(self):
        result = self._detect("Asia/Tokyo", "")
        self.assertEqual(result["status"], "timezone_only")
        self.assertEqual(result["region"], "JP")

    def test_locale_only(self):
        result = self._detect("Etc/UTC", "JP")
        self.assertEqual(result["status"], "locale_only")
        self.assertEqual(result["region"], "JP")
        self.assertEqual(result["suggested_city"], "")

    def test_unknown(self):
        result = self._detect("Etc/UTC", "")
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(result["region"], "")

    def test_ambiguous_tz_falls_back_to_locale(self):
        result = self._detect("UTC", "DE")
        self.assertEqual(result["status"], "locale_only")
        self.assertEqual(result["region"], "DE")

    def test_unmapped_tz_with_locale(self):
        result = self._detect("America/Unknown_Zone", "FR")
        self.assertEqual(result["status"], "locale_only")
        self.assertEqual(result["region"], "FR")

    def test_tz_map_loads(self):
        from backend.region_detection import _load_tz_map

        result = _load_tz_map()
        self.assertGreaterEqual(len(result), 100)
        for key, value in result.items():
            self.assertEqual(len(value.get("region", "")), 2, f"{key} has invalid region")
            self.assertTrue(value.get("suggested_city"), f"{key} has no city")

    def test_windows_timezone_registry_fallback(self):
        from backend.region_detection import _get_tz_zone

        key = MagicMock()
        winreg = SimpleNamespace(
            HKEY_LOCAL_MACHINE=object(),
            OpenKey=Mock(return_value=key),
            QueryValueEx=Mock(return_value=("Morocco Standard Time", 1)),
        )
        tzlocal = SimpleNamespace(
            get_localzone=Mock(side_effect=RuntimeError("tzlocal unavailable"))
        )
        with patch("backend.region_detection.platform.system", return_value="Windows"):
            with patch.dict("sys.modules", {"winreg": winreg, "tzlocal": tzlocal}):
                self.assertEqual(_get_tz_zone(), "Africa/Casablanca")

    def test_handler_ignores_other_actions(self):
        from backend.dispatch_settings import handle_detect_region

        send_response = Mock()
        self.assertFalse(handle_detect_region("get_model_capabilities", {}, send_response))
        send_response.assert_not_called()

    @patch("backend.region_detection.detect_region", return_value={"status": "match"})
    def test_handler_answers_detect_region(self, _detect_region):
        from backend.dispatch_settings import handle_detect_region

        responses = []

        def send_response(response):
            responses.append(response)

        self.assertTrue(
            handle_detect_region(
                "detect_region", {"id": "request-1"}, send_response
            )
        )
        self.assertEqual(
            responses,
            [{"type": "response", "id": "request-1", "data": {"status": "match"}}],
        )


if __name__ == "__main__":
    unittest.main()
