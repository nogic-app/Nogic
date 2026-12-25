
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import db
import weather_api
import weather_request


class WeatherRequestTests(unittest.TestCase):
    def test_vague_questions_use_saved_default_and_log(self):
        with patch(
            "weather_request.get_default_location",
            return_value="Casablanca, Morocco",
        ), self.assertLogs("weather_request", level="INFO") as logs:
            location = weather_request.extract_weather_location(
                "what's the weather today"
            )
        self.assertEqual(location, "Casablanca, Morocco")
        self.assertIn(
            "[WEATHER] No city detected, using default: Casablanca, Morocco",
            "\n".join(logs.output),
        )

    def test_rain_and_temperature_queries_use_default(self):
        with patch(
            "weather_request.get_default_location",
            return_value="Casablanca, Morocco",
        ):
            self.assertEqual(
                weather_request.extract_weather_location("will it rain"),
                "Casablanca, Morocco",
            )
            self.assertEqual(
                weather_request.extract_weather_location("is it hot outside"),
                "Casablanca, Morocco",
            )

    def test_named_city_overrides_default(self):
        with patch(
            "weather_request.get_default_location",
            side_effect=AssertionError("default should not be read"),
        ):
            self.assertEqual(
                weather_request.extract_weather_location(
                    "what's the weather in Paris?"
                ),
                "Paris",
            )

    def test_weather_result_includes_the_card_payload_and_location(self):
        data = {"current": {"temp": 20}}
        with (
            patch("weather_request.external_apis_enabled", return_value=True),
            patch("weather_request.search_location", return_value={
                "lat": 48.86,
                "lon": 2.35,
                "display_name": "Paris, France",
            }),
            patch("weather_request.fetch_weather", return_value=data),
            patch("weather_request.get_default_location") as get_default,
        ):
            result = weather_request.maybe_weather_answer(
                "what's the weather in Paris?", lambda _event: None, "request"
            )
        self.assertEqual(result["weather_data"], data)
        self.assertEqual(result["weather_location"], "Paris")
        get_default.assert_not_called()

    def test_conceptual_weather_question_is_not_routed(self):
        with patch("weather_request.get_default_location") as get_default:
            self.assertIsNone(
                weather_request.extract_weather_location(
                    "How does weather affect plant selection in Rabat?"
                )
            )
        get_default.assert_not_called()

    def test_empty_default_returns_a_location_prompt_without_fetching(self):
        events = []
        with patch("weather_request.get_default_location", return_value=""), patch(
            "weather_request.fetch_weather"
        ) as fetch:
            result = weather_request.maybe_weather_answer(
                "what's the weather today", events.append, "request"
            )
        self.assertIn("Set a default location", result["answer"])
        fetch.assert_not_called()


class WeatherApiTests(unittest.TestCase):
    def forecast(self, temp=20, rain=0):
        times = [f"2026-11-14T{hour:02d}:00" for hour in range(24)]
        return {
            "timezone": "Africa/Casablanca",
            "current": {
                "temperature_2m": temp,
                "apparent_temperature": temp - 1,
                "weather_code": 45,
                "time": times[0],
            },
            "daily": {
                "time": ["2026-11-14"],
                "temperature_2m_max": [24],
                "temperature_2m_min": [12],
                "precipitation_probability_max": [rain],
                "precipitation_sum": [0.2],
            },
            "hourly": {
                "time": times,
                "temperature_2m": [temp] * 24,
                "weather_code": [45] * 24,
                "precipitation_probability": [rain] * 24,
            },
        }

    def fetch(self, temp=20, rain=0):
        response = Mock()
        response.json.return_value = self.forecast(temp, rain)
        with (
            patch("weather_api.external_apis_enabled", return_value=True),
            patch("weather_api.httpx.get", return_value=response) as request,
        ):
            result = weather_api.fetch_weather(33.57, -7.59)
        return result, request

    def test_fetch_returns_structured_current_today_and_hourly_data(self):
        result, request = self.fetch()
        self.assertEqual(result["current"]["temp"], 20)
        self.assertEqual(result["current"]["condition"], "Fog")
        self.assertEqual(result["current"]["feels_like"], 19)
        self.assertEqual(result["today"]["high"], 24)
        self.assertEqual(result["today"]["low"], 12)
        self.assertEqual(len(result["hourly"]), 24)
        self.assertEqual(result["hourly"][0]["time"], "2026-11-14T00:00")
        self.assertIn("hourly", request.call_args.kwargs["params"])
        self.assertEqual(result["today"]["precipitation_sum"], 0.2)

    def test_fetch_selects_tomorrow_daily_and_hourly_forecast(self):
        forecast = self.forecast()
        tomorrow = [f"2026-11-15T{hour:02d}:00" for hour in range(24)]
        forecast["daily"]["time"].append("2026-11-15")
        forecast["daily"]["temperature_2m_max"].append(31)
        forecast["daily"]["temperature_2m_min"].append(19)
        forecast["daily"]["precipitation_probability_max"].append(10)
        forecast["daily"]["precipitation_sum"].append(0.5)
        forecast["hourly"]["time"].extend(tomorrow)
        forecast["hourly"]["temperature_2m"].extend([28] * 24)
        forecast["hourly"]["weather_code"].extend([61] * 24)
        forecast["hourly"]["precipitation_probability"].extend([10] * 24)
        response = Mock()
        response.json.return_value = forecast
        with (
            patch("weather_api.external_apis_enabled", return_value=True),
            patch("weather_api.httpx.get", return_value=response),
        ):
            result = weather_api.fetch_weather(33.57, -7.59, forecast_day=1)
        self.assertEqual(result["forecast_day"], 1)
        self.assertEqual(result["date"], "2026-11-15")
        self.assertEqual(result["today"]["high"], 31)
        self.assertEqual(result["today"]["low"], 19)
        self.assertEqual(result["hourly"][0]["time"], "2026-11-15T00:00")
        self.assertEqual(result["current"]["temp"], 28)
        self.assertIsNone(result["current"]["feels_like"])

    def test_recommendation_thresholds(self):
        self.assertEqual(self.fetch(temp=20, rain=31)[0]["recommendation"], "Bring an umbrella.")
        self.assertEqual(self.fetch(temp=9)[0]["recommendation"], "Warm clothing recommended.")
        self.assertEqual(
            self.fetch(temp=29)[0]["recommendation"],
            "Light clothing, stay hydrated.",
        )
        self.assertEqual(
            self.fetch(temp=20)[0]["recommendation"],
            "Comfortable day for outdoor activities.",
        )


class WeatherPersistenceTests(unittest.TestCase):
    def test_default_location_and_weather_card_survive_database_roundtrip(self):
        weather_data = {
            "current": {
                "temp": 20,
                "condition": "Clear Sky",
                "icon_code": 0,
                "feels_like": 19,
            },
            "today": {
                "high": 24,
                "low": 12,
                "rain_probability": 3,
                "precipitation_sum": 0.0,
            },
            "hourly": [],
            "recommendation": "Comfortable day for outdoor activities.",
            "attribution": "Weather data from Open-Meteo (CC BY 4.0).",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(db, "DB_PATH", str(root / "weather.db")),
                patch.object(db, "BACKUPS_DIR", root / "backups"),
            ):
                db.init_db()
                self.assertEqual(
                    db.get_settings()["default_location"], ""
                )
                chat = db.create_chat()
                db.save_message(
                    chat["id"],
                    "assistant",
                    "Weather in Paris",
                    weather_data=weather_data,
                    weather_location="Paris",
                )
                message = db.get_messages(chat["id"])[0]
        self.assertEqual(message["weather_data"], weather_data)
        self.assertEqual(message["weather_location"], "Paris")


if __name__ == "__main__":
    unittest.main()
