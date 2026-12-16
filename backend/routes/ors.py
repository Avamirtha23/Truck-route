
import os
import requests

# HeiGIT API URLs
GEOCODE_URL = "https://api.heigit.org/pelias/v1/search"

ROUTING_URL = (
    "https://api.heigit.org/openrouteservice/v2/"
    "directions/driving-hgv/geojson"
)


class RoutingError(Exception):
    pass


def _headers():
    key = os.getenv("ORS_API_KEY", "").strip()

    if not key or key.startswith("PASTE_"):
        raise RoutingError(
            "OpenRouteService API key is missing. "
            "Check ORS_API_KEY in backend/.env."
        )

    return {
        "Authorization": key,
        "Content-Type": "application/json"
    }


def geocode(place):
    params = {
        "text": place,
        "size": 1,
        "boundary.country": "IND"
    }

    try:
        response = requests.get(
            GEOCODE_URL,
            params=params,
            headers=_headers(),
            timeout=25
        )

        if not response.ok:
            raise RoutingError(
                f"Geocoding failed ({response.status_code}): "
                f"{response.text[:350]}"
            )

        data = response.json()
        features = data.get("features", [])

        if not features:
            raise RoutingError(
                f"Could not find location: {place}"
            )

        return features[0]["geometry"]["coordinates"]

    except requests.RequestException as exc:
        raise RoutingError(
            f"Geocoding connection error: {exc}"
        )


def get_routes(origin, destination):

    # Convert locations into coordinates
    coords = [
        geocode(origin),
        geocode(destination)
    ]

    # Use the already-defined routing URL
    url = ROUTING_URL

    # Request one normal HGV route first
    base_payload = {
        "coordinates": coords,
        "instructions": True,
        "geometry": True,
        "geometry_simplify": False,
    }

    try:
        response = requests.post(
            url,
            json=base_payload,
            headers=_headers(),
            timeout=60
        )

        if not response.ok:
            raise RoutingError(
                f"Route calculation failed ({response.status_code}): "
                f"{response.text[:350]}"
            )

        normal_features = response.json().get("features", [])

        if not normal_features:
            raise RoutingError("No route found.")

        # Calculate route distance
        distance_m = (
            normal_features[0]["properties"]["summary"]["distance"]
        )

        distance_km = distance_m / 1000

        print(f"Journey distance: {distance_km:.2f} km")

        # Long-distance: return only one route
        if distance_m > 85000:
            print("Long-distance journey: Single route selected")
            return normal_features

        # Short-distance: request alternative routes
        alternative_payload = {
            **base_payload,
            "alternative_routes": {
                "target_count": 3,
                "weight_factor": 1.4,
                "share_factor": 0.6
            }
        }

        try:
            alt_response = requests.post(
                url,
                json=alternative_payload,
                headers=_headers(),
                timeout=60
            )

            if alt_response.ok:
                alt_features = (
                    alt_response.json().get("features", [])
                )

                if alt_features:
                    print(
                        f"Alternative routes received: "
                        f"{len(alt_features)}"
                    )
                    return alt_features

            print(
                "Alternative routes unavailable. "
                "Using original route."
            )

        except requests.RequestException as error:
            print(f"Alternative route error: {error}")

        return normal_features

    except requests.RequestException as exc:
        raise RoutingError(
            f"Routing connection error: {exc}"
        )
