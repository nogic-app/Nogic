import logging
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import chat_pipeline
import log_setup
import weather_request


class WeatherContextTests(unittest.TestCase):
    def setUp(self):
        self.history = [
            {"role": "user", "content": "What's the weather in Casablanca?"},
            {
                "role": "assistant",
                "weather_data": {"current": {"temp": 20}},
                "weather_location": "Casablanca",
            },
        ]

    def test_city_follow_up_uses_previous_weather_context(self):
        self.assertEqual(
            weather_request.extract_weather_location(
                "What about Rabat?", self.history
            ),
            "Rabat",
        )

    def test_time_follow_up_reuses_latest_weather_location(self):
        self.history[-1]["weather_location"] = "Rabat"
        self.assertEqual(
            weather_request.extract_weather_location("And tomorrow?", self.history),
            "Rabat",
        )

    def test_contextual_follow_up_returns_structured_payload_and_logs(self):
        data = {"current": {"temp": 22}}
        with (
            patch("weather_request.external_apis_enabled", return_value=True),
            patch("weather_request.search_location", return_value={
                "lat": 34.02,
                "lon": -6.84,
                "display_name": "Rabat, Morocco",
            }),
            patch("weather_request.fetch_weather", return_value=data) as fetch,
            self.assertLogs("weather_request", level="INFO") as logs,
        ):
            result = weather_request.maybe_weather_answer(
                "What about Rabat?",
                lambda _event: None,
                "request",
                self.history,
            )
        self.assertEqual(result["weather_data"], data)
        self.assertEqual(result["weather_location"], "Rabat")
        fetch.assert_called_once_with(34.02, -6.84, forecast_day=0)
        self.assertIn("[WEATHER] contextual follow-up:", "\n".join(logs.output))

    def test_tomorrow_follow_up_fetches_next_day_for_last_location(self):
        data = {"current": {"temp": 28}, "forecast_day": 1}
        self.history[-1]["weather_location"] = "Rabat"
        with (
            patch("weather_request.external_apis_enabled", return_value=True),
            patch("weather_request.search_location", return_value={
                "lat": 34.02,
                "lon": -6.84,
                "display_name": "Rabat, Morocco",
            }),
            patch("weather_request.fetch_weather", return_value=data) as fetch,
        ):
            result = weather_request.maybe_weather_answer(
                "And tomorrow?", lambda _event: None, "request", self.history
            )
        self.assertEqual(result["weather_location"], "Rabat")
        fetch.assert_called_once_with(34.02, -6.84, forecast_day=1)

    def test_weather_detection_is_written_to_the_sidecar_log_file(self):
        with tempfile.TemporaryDirectory() as directory:
            log_path = Path(directory) / "sidecar-test.log"
            with patch("log_setup.today_log_path", return_value=log_path):
                handler = log_setup.DailySidecarHandler()
            handler.setFormatter(logging.Formatter("%(message)s"))
            root = logging.getLogger()
            previous_level = root.level
            root.addHandler(handler)
            root.setLevel(logging.INFO)
            try:
                weather_request._log("contextual follow-up: And tomorrow? → Rabat")
                handler.flush()
                contents = log_path.read_text(encoding="utf-8")
            finally:
                root.removeHandler(handler)
                handler.close()
                root.setLevel(previous_level)
        self.assertIn("[WEATHER] contextual follow-up: And tomorrow? → Rabat", contents)

    def test_run_chat_passes_only_recent_prior_messages_to_weather_router(self):
        messages = [
            {"role": "user", "content": "Earlier question"},
            {"role": "assistant", "content": "Earlier answer"},
            {"role": "user", "content": "What's the weather in Casablanca?"},
            {"role": "assistant", "content": "Forecast"},
            {"role": "user", "content": "What about Rabat?"},
        ]
        result_payload = {
            "answer": "Weather in Rabat",
            "weather_data": {"current": {"temp": 22}},
            "weather_location": "Rabat",
        }
        with (
            patch("chat_pipeline.subconscious.note_chat_activity"),
            patch(
                "chat_attachments.maybe_weather_answer",
                return_value=result_payload,
            ) as route,
        ):
            result = chat_pipeline.run_chat(
                model="model",
                question="What about Rabat?",
                messages=messages,
                modes={},
                emit=lambda _event: None,
                req_id="request",
            )
        self.assertEqual(result["weather_data"], result_payload["weather_data"])
        self.assertEqual(route.call_args.args[3], messages[-4:-1])

    def test_follow_up_does_not_cross_unrelated_turns_or_ten_words(self):
        history = [
            *self.history,
            {"role": "user", "content": "What is a cactus?"},
            {"role": "assistant", "content": "A cactus is a succulent."},
        ]
        self.assertIsNone(
            weather_request.extract_weather_location("What about Rabat?", history)
        )
        self.assertIsNone(
            weather_request.extract_weather_location(
                "What about Rabat and how does that compare with Casablanca today?",
                self.history,
            )
        )


if __name__ == "__main__":
    unittest.main()
