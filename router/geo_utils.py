"""
geo_utils.py — Geographic utility functions.

Haversine distance, point-to-segment projection, and route-corridor filtering
are all done in pure Python / numpy — no external API calls.
"""
import math
from typing import Tuple

EARTH_RADIUS_MILES = 3958.8


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Return the great-circle distance in miles between two geographic points.
    """
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(a))


def _dot(ax, ay, bx, by) -> float:
    return ax * bx + ay * by


def point_to_segment_distance(
    px: float, py: float,
    ax: float, ay: float,
    bx: float, by: float,
) -> Tuple[float, float]:
    """
    Return (distance_miles, t) where t ∈ [0,1] is the projection parameter
    along segment A→B closest to point P (in lat/lon space approximated as flat).

    For short distances (<500 mi) flat approximation is accurate enough.
    """
    abx, aby = bx - ax, by - ay
    apx, apy = px - ax, py - ay
    ab_sq = _dot(abx, aby, abx, aby)
    if ab_sq == 0:
        # Degenerate segment (A == B)
        return haversine(py, px, ay, ax), 0.0
    t = max(0.0, min(1.0, _dot(apx, apy, abx, aby) / ab_sq))
    closest_x = ax + t * abx
    closest_y = ay + t * aby
    return haversine(py, px, closest_y, closest_x), t


def project_stations_onto_route(
    stations: list[dict],
    route_coords: list[tuple],  # list of (lon, lat) from ORS
    max_off_route_miles: float = 10.0,
) -> list[dict]:
    """
    For each station, find its closest point on the route polyline.
    Returns stations enriched with:
        dist_along_route  — cumulative miles along route to the projection point
        off_route_miles   — perpendicular distance from route in miles

    Only stations within `max_off_route_miles` of the route are returned,
    sorted by dist_along_route.
    """
    # Pre-compute cumulative distances along route segments (lon,lat) → miles
    segment_starts = []  # cumulative miles at each vertex
    cum = 0.0
    for i, (lon, lat) in enumerate(route_coords):
        if i == 0:
            segment_starts.append(0.0)
        else:
            prev_lon, prev_lat = route_coords[i - 1]
            cum += haversine(prev_lat, prev_lon, lat, lon)
            segment_starts.append(cum)

    total_route_miles = segment_starts[-1]

    # Optimization: Group stations by exact (lat, lon) coordinates.
    # Since we use state centroids, there are only ~50 unique coordinates.
    unique_coords = {}
    for station in stations:
        coord = (station.get("lat"), station.get("lon"))
        if coord[0] is None or coord[1] is None:
            continue
        if coord not in unique_coords:
            unique_coords[coord] = []
        unique_coords[coord].append(station)

    enriched = []
    
    # Calculate projection once per unique location
    for (slat, slon), grouped_stations in unique_coords.items():
        best_dist_off = float("inf")
        best_dist_along = 0.0

        for i in range(len(route_coords) - 1):
            alon, alat = route_coords[i]
            blon, blat = route_coords[i + 1]
            # point_to_segment_distance logic inline or via call
            dist_off, t = point_to_segment_distance(slon, slat, alon, alat, blon, blat)
            if dist_off < best_dist_off:
                best_dist_off = dist_off
                seg_len = haversine(alat, alon, blat, blon)
                best_dist_along = segment_starts[i] + t * seg_len

        if best_dist_off <= max_off_route_miles:
            # Apply the result to all stations at this location
            for station in grouped_stations:
                enriched.append({
                    **station,
                    "dist_along_route": best_dist_along,
                    "off_route_miles": best_dist_off,
                })

    enriched.sort(key=lambda s: s["dist_along_route"])
    return enriched, total_route_miles
