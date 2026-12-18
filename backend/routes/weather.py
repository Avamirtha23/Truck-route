
import requests
import time
from django.core.cache import cache

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

CACHE_SECONDS = 1800
BATCH_SIZE = 20
MAX_ATTEMPTS = 4


def _cache_key(lat, lon):
    return f"weather:{round(lat, 3)}:{round(lon, 3)}"


def _format_forecast(data):
    hourly = data.get("hourly", {})

    result = {
        "times": hourly.get("time", []),
        "wind": hourly.get("wind_speed_10m", []),
        "rain": hourly.get("precipitation", []),
        "snow": hourly.get("snowfall", [])
    }

    if not result["times"]:
        raise ValueError("Weather API returned no hourly forecast data.")

    return result


def _fetch_batch(coordinates):
    params = {
        "latitude": ",".join(str(lat) for lat, lon in coordinates),
        "longitude": ",".join(str(lon) for lat, lon in coordinates),
        "hourly": "wind_speed_10m,precipitation,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "auto",
        "forecast_days": 3
    }

    for attempt in range(MAX_ATTEMPTS):
        try:
            response = requests.get(
                WEATHER_URL,
                params=params,
                timeout=60
            )

            if response.status_code == 429:
                print("OPEN-METEO ERROR:", response.text)
                print("RESPONSE HEADERS:", dict(response.headers))

                if attempt == MAX_ATTEMPTS - 1:
                    response.raise_for_status()

                wait_time = min(30, 5 * (2 ** attempt))
                print(f"Open-Meteo rate limit reached. Waiting {wait_time}s.")
                time.sleep(wait_time)
                continue

            if response.status_code in (500, 502, 503, 504):
                if attempt == MAX_ATTEMPTS - 1:
                    response.raise_for_status()

                time.sleep(2 ** attempt)
                continue

            response.raise_for_status()

            data = response.json()

            # Multiple coordinates return a list of forecast objects.
            if isinstance(data, dict):
                data = [data]

            if len(data) != len(coordinates):
                raise ValueError(
                    "Weather API returned an unexpected number of locations."
                )

            return [_format_forecast(item) for item in data]

        except (requests.Timeout, requests.ConnectionError):
            if attempt == MAX_ATTEMPTS - 1:
                raise

            time.sleep(2 ** attempt)

    raise Exception("Weather API unavailable after multiple attempts.")


def get_forecasts(coordinates, departure_iso=None):
    """
    Get forecasts for multiple checkpoint coordinates.
    Uses individual coordinate caching and batch API requests.
    Results are returned in the same order as coordinates.
    """

    results = [None] * len(coordinates)
    missing = {}

    # First check the cache.
    for index, (lat, lon) in enumerate(coordinates):
        key = _cache_key(lat, lon)
        cached = cache.get(key)

        if cached is not None:
            results[index] = cached
        else:
            # Avoid requesting the same rounded coordinate twice.
            missing.setdefault(key, {
                "coordinate": (lat, lon),
                "indices": []
            })
            missing[key]["indices"].append(index)

    # Request only coordinates that are not cached.
    missing_items = list(missing.items())

    for start in range(0, len(missing_items), BATCH_SIZE):
        batch_items = missing_items[start:start + BATCH_SIZE]

        batch_coordinates = [
            item["coordinate"] for key, item in batch_items
        ]

        forecasts = _fetch_batch(batch_coordinates)

        for (key, item), forecast in zip(batch_items, forecasts):
            cache.set(key, forecast, CACHE_SECONDS)

            for index in item["indices"]:
                results[index] = forecast

    return results


# Backward-compatible single-location function.
def get_forecast(lat, lon, departure_iso):
    return get_forecasts([(lat, lon)], departure_iso)[0]
