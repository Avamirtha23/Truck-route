
import json
from datetime import datetime

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .ors import get_routes, RoutingError
from .engine import analyze


@csrf_exempt
def routes_api(request):

    if request.method != "POST":
        return JsonResponse({"error": "Use POST."}, status=405)

    try:
        body = json.loads(request.body or "{}")

        origin = str(body.get("origin", "")).strip()
        destination = str(body.get("destination", "")).strip()
        departure_text = str(body.get("departure_datetime", "")).strip()

        weight = float(body.get("load_weight_lb", 0))
        interval = int(body.get("sampling_interval_miles", 25))

        # Validate input
        if not origin or not destination or not departure_text:
            return JsonResponse({
                "error": "Origin, destination and departure date/time are required."
            }, status=400)

        if weight < 0:
            return JsonResponse({
                "error": "Load weight cannot be negative."
            }, status=400)

        if interval not in (10, 25, 50):
            return JsonResponse({
                "error": "Sampling interval must be 10, 25 or 50 miles."
            }, status=400)

        # Convert departure time
        departure = datetime.fromisoformat(
            departure_text.replace("Z", "+00:00")
        )

        # Get routes from routing API
        features = get_routes(origin, destination)

        if not features:
            return JsonResponse({
                "error": "No routes were found for this journey."
            }, status=404)

        # Calculate route distance
        route_distance_km = (
            features[0]["properties"]["summary"]["distance"] / 1000
        )

        # Detect long-distance journey
        is_long_distance = route_distance_km > 85

        route_message = None

        if is_long_distance:
            route_message = (
                "Your selected journey is a long-distance trip. "
                "Only one complete route will be provided because "
                "alternative route generation is limited by the routing service. "
                "Weather forecasts and risk analysis will still be available."
            )

        # Perform weather and risk analysis
        routes = analyze(features, departure, interval, weight)

        # Return response
        return JsonResponse({
            "origin": origin,
            "destination": destination,
            "departure_datetime": departure.isoformat(),
            "load_weight_lb": weight,
            "sampling_interval_miles": interval,

            "route_mode": "single" if is_long_distance else "alternatives",
            "route_distance_km": round(route_distance_km, 2),
            "route_message": route_message,

            "routes_returned": len(routes),

            "recommended_route_id": next(
                (r["id"] for r in routes if r.get("recommended")),
                None
            ),

            "routes": routes
        })

    except RoutingError as exc:
        return JsonResponse({"error": str(exc)}, status=502)

    except ValueError as exc:
        return JsonResponse({
            "error": f"Invalid input: {str(exc)}"
        }, status=400)

    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=500)
