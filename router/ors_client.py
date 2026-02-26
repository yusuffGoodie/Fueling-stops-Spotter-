"""
ors_client.py — OpenRouteService API wrapper.

Strategy (minimizing API calls):
  1. Geocode both start and end in ONE batch call → 2 geocode requests (or 1 matrix)
  2. Get directions (driving-car) in ONE call → full route polyline + distance

Total external API calls: 2-3 at most, ideally 2.
"""
import logging
import openrouteservice
from openrouteservice import convert
from django.conf import settings

logger = logging.getLogger(__name__)


def _get_client() -> openrouteservice.Client:
    api_key = settings.ORS_API_KEY
    if not api_key:
        raise ValueError(
            "ORS_API_KEY is not set. Please add it to your .env file. "
            "Get a free key at https://openrouteservice.org/dev/#/signup"
        )
    return openrouteservice.Client(key=api_key)


def geocode_location(client: openrouteservice.Client, location: str) -> tuple[float, float]:
    """
    Geocode a text address within the US.
    Returns (longitude, latitude) — ORS coordinate order.
    """
    result = client.pelias_search(
        text=location,
        country="USA",
        size=1,
    )
    features = result.get("features", [])
    if not features:
        raise ValueError(f"Could not geocode location: '{location}'")
    coords = features[0]["geometry"]["coordinates"]  # [lon, lat]
    name = features[0]["properties"].get("label", location)
    logger.info("Geocoded '%s' → %s (%s)", location, coords, name)
    return tuple(coords), name  # (lon, lat), display_name


def get_route(
    start: str,
    end: str,
) -> dict:
    """
    Geocode start/end and fetch driving directions.

    Returns:
        {
            start_coords: (lon, lat),
            end_coords: (lon, lat),
            start_label: str,
            end_label: str,
            polyline_coords: [(lon, lat), ...],   # full route geometry
            distance_miles: float,
            duration_seconds: float,
        }

    API calls: 2 geocode + 1 directions = 3 total (geocodes can be skipped
    if caller passes coordinates directly).
    """
    client = _get_client()

    # --- Geocode (2 calls) ---
    start_coords, start_label = geocode_location(client, start)
    end_coords, end_label = geocode_location(client, end)

    # --- Directions (1 call) ---
    logger.info("Fetching route from %s to %s", start_coords, end_coords)
    directions = client.directions(
        coordinates=[list(start_coords), list(end_coords)],
        profile="driving-car",
        format="geojson",
        radiuses=[-1, -1],  # snap to nearest road regardless of distance
    )

    # Extract geometry: list of [lon, lat] coordinates
    geometry = directions["features"][0]["geometry"]["coordinates"]
    polyline_coords = [tuple(c) for c in geometry]  # (lon, lat)

    # Distance and duration from summary
    summary = directions["features"][0]["properties"]["summary"]
    distance_meters = summary["distance"]
    distance_miles = distance_meters / 1609.344
    duration_seconds = summary["duration"]

    logger.info(
        "Route fetched: %.1f miles, %d waypoints",
        distance_miles,
        len(polyline_coords),
    )

    return {
        "start_coords": start_coords,
        "end_coords": end_coords,
        "start_label": start_label,
        "end_label": end_label,
        "polyline_coords": polyline_coords,
        "distance_miles": distance_miles,
        "duration_seconds": duration_seconds,
    }
