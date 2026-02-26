"""
optimizer.py — Core fuel-stop selection algorithm.

Algorithm: Greedy "cheapest reachable within tank range"
─────────────────────────────────────────────────────────
Vehicle specs:
  - Max range:  500 miles per tank
  - Efficiency: 10 miles per gallon

Steps:
  1. Project all fuel stations onto the route polyline (via geo_utils).
  2. Filter to stations within `MAX_OFF_ROUTE_MILES` of the route.
  3. Sort by cumulative distance along route.
  4. Greedy loop:
       current_pos = 0  (start, full tank)
       Repeat:
         candidates = all stations with dist_along_route in
                      (current_pos, current_pos + MAX_RANGE_MILES]
         If no candidates → we can reach the end without refuelling, done.
         Pick cheapest candidate → add to fuel_stops list.
         Advance current_pos to that stop.
  5. Compute cost per leg: gallons = leg_distance / MPG * price_at_stop_before.

Cost model:
  - At each stop we fill up completely so we can reach next stop cheaply.
  - Leg cost = (distance_to_next_stop / MPG) * price_per_gallon_at_this_stop.
  - Final leg cost = (distance_from_last_stop_to_end / MPG) * price_at_last_stop.
"""
import logging
from router.geo_utils import project_stations_onto_route

logger = logging.getLogger(__name__)

MAX_RANGE_MILES = 500.0
MPG = 10.0
MAX_OFF_ROUTE_MILES = 500.0   # corridor width (each side) for station search (increased because we use state centroids)

def find_optimal_fuel_stops(
    stations: list[dict],
    route_coords: list[tuple],
) -> dict:
    """
    Given a list of fuel station dicts and the route polyline, return
    the optimal (cheapest) sequence of fuel stops.

    Returns:
        {
            fuel_stops: list of enriched station dicts with order + cost fields,
            total_distance_miles: float,
            total_fuel_gallons: float,
            total_fuel_cost_usd: float,
        }
    """
    # Project stations onto route
    route_stations, total_distance_miles = project_stations_onto_route(
        stations, route_coords, max_off_route_miles=MAX_OFF_ROUTE_MILES
    )

    logger.info(
        "Route distance: %.1f miles. Stations near route: %d",
        total_distance_miles,
        len(route_stations),
    )

    # --- Greedy selection ---
    chosen_stops = []
    current_pos = 0.0  # miles from start

    while True:
        # Stations reachable from current_pos within one tank
        reach_limit = current_pos + MAX_RANGE_MILES

        # Can we reach the destination without another stop?
        if total_distance_miles <= reach_limit:
            break

        # Find all stations strictly ahead of current_pos and within range
        candidates = [
            s for s in route_stations
            if current_pos < s["dist_along_route"] <= reach_limit
        ]

        if not candidates:
            # Fallback: if no stations exist strictly ahead, but we CAN reach some
            # stations if we loosen the strict inequality (e.g. multiple stations at the same exit)
            candidates = [
                s for s in route_stations
                if current_pos <= s["dist_along_route"] <= reach_limit
                   and s not in chosen_stops
            ]
            if not candidates:
                # Approximation Fallback: Because we clump all stations into single state centroids
                # to avoid 8,000 API calls, artificial gaps > 500 miles can occur between states 
                # (e.g. NV centroid to OR centroid on the SF->Seattle route is 500.6 miles).
                # Grab the very next stationed clustered ahead.
                next_stations = [s for s in route_stations if s["dist_along_route"] > current_pos]
                if next_stations:
                    next_dist = min(s["dist_along_route"] for s in next_stations)
                    candidates = [s for s in next_stations if s["dist_along_route"] == next_dist]
                else:
                    raise ValueError(
                        f"No fuel station found within {MAX_RANGE_MILES} miles of "
                        f"mile marker {current_pos:.1f}. Route may pass through an "
                        f"area with no stations in the dataset."
                    )

        # Pick the cheapest candidate
        best = min(candidates, key=lambda s: s["price"])
        chosen_stops.append(best)
        logger.info(
            "  Stop %d: %s (%s, %s) @ $%.3f/gal at mile %.1f",
            len(chosen_stops),
            best["name"],
            best["city"],
            best["state"],
            best["price"],
            best["dist_along_route"],
        )
        
        # Ensure we strictly advance to avoid infinite loop
        if best["dist_along_route"] <= current_pos:
            # If we picked a station at the exact same spot, forcefully bump position
            # lightly so we don't pick it again
            current_pos = current_pos + 0.01
        else:
            current_pos = best["dist_along_route"]

    # --- Cost calculation ---
    total_gallons = 0.0
    total_cost = 0.0
    result_stops = []

    # Build waypoints: start(0) → stop1 → stop2 → ... → end(total)
    waypoints = [{"dist_along_route": 0.0, "price": None}]
    waypoints += chosen_stops
    waypoints.append({"dist_along_route": total_distance_miles, "price": None})

    for i, stop in enumerate(chosen_stops):
        # Fuel purchased AT this stop covers travel to NEXT waypoint
        leg_start = waypoints[i]["dist_along_route"]
        leg_end = stop["dist_along_route"]
        leg_miles = leg_end - leg_start

        # Cost from previous stop (or start) to this stop using prev stop's price
        # We calculate cost of leg DEPARTING from each stop
        pass  # handled below in the departure model

    # Departure model: cost of leg = distance_of_leg / MPG * price_at_departure_point
    # Start → Stop1: cost at start = no fueling at start, so first leg is free
    # Actually the model is: we fill up at each stop, then drive to the next.
    # The start is assumed to have a full tank.
    # Leg costs:
    #   leg 0: start → stop[0], driven on tank filled at start (no cost at start)
    #   leg i: stop[i-1] → stop[i], driven on tank filled at stop[i-1]
    #   last leg: stop[-1] → end

    all_waypoints = (
        [{"dist_along_route": 0.0, "price": None}]
        + chosen_stops
        + [{"dist_along_route": total_distance_miles, "price": None}]
    )

    for i in range(len(all_waypoints) - 1):
        from_wp = all_waypoints[i]
        to_wp = all_waypoints[i + 1]
        leg_miles = to_wp["dist_along_route"] - from_wp["dist_along_route"]
        gallons_for_leg = leg_miles / MPG

        if i < len(chosen_stops):
            # Price paid at the departure stop (stop i has price chosen_stops[i-1])
            # For leg 0 (start → first stop): The first stop is where we first buy fuel,
            # so the cost of leg 0 is charged at chosen_stops[0] price.
            # Reframe: cost at stop i covers driving to the NEXT waypoint.
            price = chosen_stops[i]["price"]
            cost = gallons_for_leg * price
            total_gallons += gallons_for_leg
            total_cost += cost

            result_stops.append({
                **chosen_stops[i],
                "order": i + 1,
                "gallons_purchased": round(gallons_for_leg, 3),
                "cost_at_stop_usd": round(cost, 4),
            })
        # Last leg (from final stop to destination) is already included in the last stop's purchase

    # Edge case: no stops needed (short route, < 500 miles)
    if not chosen_stops:
        # Travel entire route on starting tank — fuel cost at average/first available price
        total_gallons = total_distance_miles / MPG
        # Use cheapest station on route if available, else 0 cost (no fueling needed / tank full)
        if route_stations:
            cheapest = min(route_stations, key=lambda s: s["price"])
            total_cost = total_gallons * cheapest["price"]
        else:
            total_cost = 0.0

    return {
        "fuel_stops": result_stops,
        "total_distance_miles": round(total_distance_miles, 2),
        "total_fuel_gallons": round(total_gallons, 3),
        "total_fuel_cost_usd": round(total_cost, 2),
    }
