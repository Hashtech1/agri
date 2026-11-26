"""Weather lookup through Open-Meteo (free, no API key).

Provides current conditions for disease-risk alerts and a recent climate summary
(average temperature, humidity and monthly rainfall) to pre-fill the crop advisor.
"""
from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request

log = logging.getLogger(__name__)

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
CACHE_TTL = 30 * 60  # seconds
PAST_DAYS = 90


class WeatherError(RuntimeError):
    """Raised when weather data cannot be fetched. The message is safe to show to users."""


class WeatherService:
    def __init__(self, timeout: float = 6.0):
        self.timeout = timeout
        self._cache: dict[tuple, tuple[float, dict]] = {}

    # ------------------------------------------------------------------ http
    def _get_json(self, url: str, params: dict) -> dict:
        full = f"{url}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(full, headers={"User-Agent": "ai-smart-agriculture/2.0"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            log.warning("Weather request failed: %s", exc)
            raise WeatherError("Weather data is not available right now. Enter the values by hand.")

    # ------------------------------------------------------------------ public api
    def geocode(self, query: str) -> dict:
        query = (query or "").strip()
        if len(query) < 2:
            raise WeatherError("Enter a town or city name.")
        data = self._get_json(GEOCODE_URL, {"name": query, "count": 1, "language": "en", "format": "json"})
        results = data.get("results") or []
        if not results:
            raise WeatherError(f"No place found for “{query}”. Check the spelling or use your location.")
        r = results[0]
        return {
            "name": r.get("name", query),
            "region": r.get("admin1"),
            "country": r.get("country"),
            "latitude": r["latitude"],
            "longitude": r["longitude"],
        }

    def get_weather(self, latitude: float, longitude: float) -> dict:
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise WeatherError("The location is not valid.")
        key = (round(latitude, 2), round(longitude, 2))
        cached = self._cache.get(key)
        if cached and time.time() - cached[0] < CACHE_TTL:
            return cached[1]

        data = self._get_json(FORECAST_URL, {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,precipitation",
            "hourly": "relative_humidity_2m",
            "daily": "temperature_2m_mean,precipitation_sum",
            "past_days": PAST_DAYS,
            "forecast_days": 1,
            "timezone": "auto",
        })
        result = self._summarise(data)
        self._cache[key] = (time.time(), result)
        return result

    # ------------------------------------------------------------------ parsing
    @staticmethod
    def _mean(values) -> float | None:
        clean = [v for v in values or [] if isinstance(v, (int, float))]
        return sum(clean) / len(clean) if clean else None

    def _summarise(self, data: dict) -> dict:
        current = data.get("current") or {}
        daily = data.get("daily") or {}
        hourly = data.get("hourly") or {}

        rain_days = [v for v in daily.get("precipitation_sum", []) if isinstance(v, (int, float))]
        monthly_rain = (sum(rain_days) / len(rain_days) * 30) if rain_days else None
        avg_temp = self._mean(daily.get("temperature_2m_mean"))
        avg_hum = self._mean(hourly.get("relative_humidity_2m"))

        if current.get("temperature_2m") is None and avg_temp is None:
            raise WeatherError("Weather data is not available for this location.")

        def r(x, n=1):
            return None if x is None else round(x, n)

        return {
            "current": {
                "temperature": r(current.get("temperature_2m")),
                "humidity": r(current.get("relative_humidity_2m"), 0),
                "precipitation": r(current.get("precipitation")),
            },
            "climate": {
                "temperature": r(avg_temp),
                "humidity": r(avg_hum, 0),
                "rainfall": r(monthly_rain, 0),
                "window_days": len(rain_days),
            },
            "source": "Open-Meteo",
        }
