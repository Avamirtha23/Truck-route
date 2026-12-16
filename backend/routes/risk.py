LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"]
SCORES = {name: i for i, name in enumerate(LEVELS)}

def classify(value, thresholds):
    # thresholds are upper boundaries; each band is [lower, upper)
    for upper, level in thresholds:
        if value < upper:
            return level
    return "No Travel"

def classify_weather(wind_mph, rain_in_hr, snow_in_hr, load_weight_lb):
    wind_mph, rain_in_hr, snow_in_hr = float(wind_mph), float(rain_in_hr), float(snow_in_hr)
    if wind_mph < 25: wind = "Low"
    elif wind_mph < 35: wind = "Moderate"
    elif wind_mph < 45: wind = "High"
    elif wind_mph < 55: wind = "Severe"
    else: wind = "No Travel"

    if rain_in_hr < 0.10: rain = "Low"
    elif rain_in_hr < 0.25: rain = "Moderate"
    elif rain_in_hr < 0.50: rain = "High"
    elif rain_in_hr <= 1.00: rain = "Severe"
    else: rain = "No Travel"

    if snow_in_hr < 0.5: snow = "Low"
    elif snow_in_hr < 1.0: snow = "Moderate"
    elif snow_in_hr < 2.0: snow = "High"
    elif snow_in_hr <= 3.0: snow = "Severe"
    else: snow = "No Travel"

    level = max([wind, rain, snow], key=lambda x: SCORES[x])

    # Load rules are applied after classification and never reduce risk.
    if wind_mph >= 55:
        level = "No Travel"
    elif 45 <= wind_mph < 55 and float(load_weight_lb) > 30000:
        level = "No Travel"
    elif 35 <= wind_mph < 45 and float(load_weight_lb) > 40000:
        level = max([level, "Severe"], key=lambda x: SCORES[x])

    return {"level": level, "wind_level": wind, "rain_level": rain, "snow_level": snow,
            "score": SCORES[level]}

def rank_routes(routes):
    def key(route):
        has_no_travel = any(cp["risk"]["level"] == "No Travel" for cp in route["checkpoints"])
        return (has_no_travel, route["miles_by_level"]["Severe"],
                route["miles_by_level"]["High"], route["average_risk_score"],
                route["duration_seconds"])
    return sorted(routes, key=key)
