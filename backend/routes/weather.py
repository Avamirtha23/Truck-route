
import requests
import time
from django.core.cache import cache

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"


def get_forecast(lat, lon, departure_iso):
    # Reuse the same forecast for nearby calls at the same coordinates.
    key = f"weather:{round(lat, 3)}:{round(lon, 3)}"

    cached = cache.get(key)
    if cached is not None:
        return cached

    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "wind_speed_10m,precipitation,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "auto",
        "forecast_days": 3
    }

    max_attempts = 4

    for attempt in range(max_attempts):
        try:
            response = requests.get(
                WEATHER_URL,
                params=params,
                timeout=30
            )

            # Retry temporary server errors and rate limits.
            if response.status_code in (429, 500, 502, 503, 504):
                if attempt == max_attempts - 1:
                    response.raise_for_status()

                wait_time = 2 ** attempt
                print(
                    f"Weather API returned {response.status_code}. "
                    f"Retrying in {wait_time} seconds..."
                )
                time.sleep(wait_time)
                continue

            response.raise_for_status()

            data = response.json()
            hourly = data.get("hourly", {})

            result = {
                "times": hourly.get("time", []),
                "wind": hourly.get("wind_speed_10m", []),
                "rain": hourly.get("precipitation", []),
                "snow": hourly.get("snowfall", [])
            }

            if not result["times"]:
                raise ValueError("Weather API returned no hourly forecast data.")

            # Cache successful results for 30 minutes.
            cache.set(key, result, 1800)

            return result

        except (requests.Timeout, requests.ConnectionError):
            if attempt == max_attempts - 1:
                raise

            wait_time = 2 ** attempt
            print(f"Weather connection failed. Retrying in {wait_time} seconds...")
            time.sleep(wait_time)

    raise Exception("Weather API is unavailable after multiple attempts.")
