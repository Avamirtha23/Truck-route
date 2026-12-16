
import time
import requests
import math
from datetime import datetime, timedelta

from .risk import classify_weather, rank_routes
from .weather import get_forecast


MILES_PER_METER = 1 / 1609.344


# --------------------------------------------------
# WEATHER API RETRY
# --------------------------------------------------

def get_forecast_with_retry(lat, lon, departure_iso, max_attempts=4):

    for attempt in range(max_attempts):

        try:
            return get_forecast(lat, lon, departure_iso)

        except requests.HTTPError as error:

            response = error.response
            status_code = response.status_code if response is not None else 0

            if status_code not in (429, 500, 502, 503, 504):
                raise

            if attempt == max_attempts - 1:
                raise

            wait_time = 2 ** (attempt + 1)

            print(
                f"Weather API error {status_code}. "
                f"Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)

        except (requests.Timeout, requests.ConnectionError):

            if attempt == max_attempts - 1:
                raise

            wait_time = 2 ** (attempt + 1)

            print(
                f"Weather connection error. "
                f"Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)

    raise Exception("Weather API unavailable after multiple attempts.")


# --------------------------------------------------
# DISTANCE CALCULATION
# --------------------------------------------------

def haversine(a, b):

    lon1, lat1 = map(math.radians, a)
    lon2, lat2 = map(math.radians, b)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 3958.8 * 2 * math.asin(math.sqrt(h))


# --------------------------------------------------
# BUILD ROUTE TIMELINE
# --------------------------------------------------

def build_timeline(feature):

    coords = feature["geometry"]["coordinates"]

    props = feature.get("properties", {})
    summary = props.get("summary", {})

    total_distance_m = float(summary.get("distance", 0))
    total_duration = float(summary.get("duration", 0))

    points = [(0.0, 0.0)]

    segments = props.get("segments", [])
    steps = segments[0].get("steps", []) if segments else []

    for step in steps:

        wp = step.get("way_points", [])

        if len(wp) == 2:
            points.append(
                (int(wp[1]), float(step.get("duration", 0)))
            )

    if len(points) <= 1:
        points = [
            (0.0, 0.0),
            (len(coords) - 1, total_duration)
        ]

    timeline = []

    elapsed = 0.0
    prev_idx = 0

    for idx, duration in points[1:]:

        if idx < prev_idx:
            continue

        elapsed += duration

        timeline.append((idx, elapsed))
        prev_idx = idx

    if not timeline or timeline[-1][0] < len(coords) - 1:

        timeline.append(
            (len(coords) - 1, total_duration)
        )

    return coords, timeline, total_distance_m, total_duration


# --------------------------------------------------
# FIND CHECKPOINT ETA
# --------------------------------------------------

def elapsed_at_index(index, timeline):

    previous_idx = 0
    previous_time = 0.0

    for idx, seconds in timeline:

        if index <= idx:

            span = max(1, idx - previous_idx)

            return (
                previous_time
                + (seconds - previous_time)
                * (index - previous_idx) / span
            )

        previous_idx = idx
        previous_time = seconds

    return previous_time


# --------------------------------------------------
# ANALYZE ONE ROUTE
# --------------------------------------------------

def sample_route(feature, departure, interval_miles, load_weight):

    coords, timeline, distance_m, duration = build_timeline(feature)

    cumulative = [0.0]

    for i in range(1, len(coords)):

        cumulative.append(
            cumulative[-1] + haversine(coords[i - 1], coords[i])
        )

    total_miles = cumulative[-1]

    # Generate checkpoint distances
    targets = []

    mile = min(float(interval_miles), total_miles)

    while mile < total_miles:

        targets.append(mile)
        mile += float(interval_miles)

    if not targets or not math.isclose(
        targets[-1], total_miles, abs_tol=0.1
    ):
        targets.append(total_miles)

    checkpoints = []

    previous_mile = 0.0

    for target in targets:

        index = next(
            (
                i for i, value in enumerate(cumulative)
                if value >= target
            ),
            len(coords) - 1
        )

        coord = coords[index]

        elapsed = elapsed_at_index(index, timeline)

        eta = departure + timedelta(seconds=elapsed)

        interval = max(0.0, target - previous_mile)

        checkpoints.append({
            "index": len(checkpoints),
            "coordinates": coord,
            "lat": coord[1],
            "lon": coord[0],
            "mile": round(target, 2),
            "interval_miles": round(interval, 2),
            "eta": eta.isoformat(),
            "elapsed_seconds": elapsed
        })

        previous_mile = target

    # --------------------------------------------------
    # WEATHER DATA FOR EACH CHECKPOINT
    # --------------------------------------------------

    for cp in checkpoints:

        forecast = get_forecast_with_retry(
            cp["lat"],
            cp["lon"],
            departure.isoformat()
        )

        if not forecast["times"]:
            raise ValueError(
                "Weather provider returned an empty hourly forecast."
            )

        eta_naive = datetime.fromisoformat(
            cp["eta"]
        ).replace(tzinfo=None)

        available = []

        for i, stamp in enumerate(forecast["times"]):

            forecast_time = datetime.fromisoformat(stamp)

            delta = abs(
                (forecast_time - eta_naive).total_seconds()
            )

            available.append((delta, i))

        _, wi = min(available)

        wind = float(forecast["wind"][wi] or 0)
        rain = float(forecast["rain"][wi] or 0)
        snow = float(forecast["snow"][wi] or 0)

        cp["weather"] = {
            "wind_mph": wind,
            "rain_in_hr": rain,
            "snow_in_hr": snow,
            "forecast_time": forecast["times"][wi]
        }

        # Calculate weather risk
        cp["risk"] = classify_weather(
            wind,
            rain,
            snow,
            load_weight
        )

        # Store forecast data for the 48-hour heatmap
        series = []

        departure_naive = departure.replace(tzinfo=None)

        for i, stamp in enumerate(forecast["times"]):

            forecast_time = datetime.fromisoformat(stamp)

            offset = round(
                (forecast_time - departure_naive).total_seconds() / 3600
            )

            if 0 <= offset <= 48:

                series.append({
                    "hour": offset,
                    "wind_mph": forecast["wind"][i] or 0,
                    "rain_in_hr": forecast["rain"][i] or 0,
                    "snow_in_hr": forecast["snow"][i] or 0
                })

        cp["forecast"] = series

    # --------------------------------------------------
    # CALCULATE RISK SUMMARY
    # --------------------------------------------------

    miles = {
        level: 0.0
        for level in [
            "Low",
            "Moderate",
            "High",
            "Severe",
            "No Travel"
        ]
    }

    for cp in checkpoints:

        level = cp["risk"]["level"]

        if level in miles:
            miles[level] += cp["interval_miles"]

    avg = sum(
        cp["risk"]["score"] * cp["interval_miles"]
        for cp in checkpoints
    ) / max(total_miles, 0.001)

    return {
        "geometry": coords,
        "distance_miles": round(total_miles, 2),
        "duration_seconds": duration,
        "duration_minutes": round(duration / 60),
        "checkpoints": checkpoints,
        "miles_by_level": {
            k: round(v, 2) for k, v in miles.items()
        },
        "average_risk_score": round(avg, 3)
    }


# --------------------------------------------------
# ANALYZE AND RANK ALL ROUTES
# --------------------------------------------------

def analyze(features, departure, interval_miles, load_weight):

    routes = []

    for i, feature in enumerate(features):

        item = sample_route(
            feature,
            departure,
            interval_miles,
            load_weight
        )

        item["id"] = i + 1
        item["name"] = f"Route {i + 1}"

        routes.append(item)

    ranked = rank_routes(routes)

    for position, route in enumerate(ranked):

        route["rank"] = position + 1
        route["recommended"] = position == 0

        route["recommendation_reason"] = (
            "Best route by the assessment ranking: "
            "No Travel avoidance, Severe miles, High miles, "
            "average risk, then travel time."
            if position == 0
            else f"Ranked #{position + 1} using the assessment ranking criteria."
        )

    return ranked
