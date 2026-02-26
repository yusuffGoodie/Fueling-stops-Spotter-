import json
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fuel_route.settings")
django.setup()

from router.ors_client import get_route
from router.data_loader import get_fuel_stations
from router.geo_utils import project_stations_onto_route
from router.optimizer import MAX_OFF_ROUTE_MILES

start = "San Francisco, CA"
end = "Seattle, WA"

print("Fetching route...")
route_data = get_route(start, end)
print(f"Route fetched. Total distance: {route_data['distance_miles']}")

print("Fetching stations...")
stations = get_fuel_stations()
print(f"Total stations loaded: {len(stations)}")

print("Projecting stations onto route...")
route_stations, total_dist = project_stations_onto_route(stations, route_data["polyline_coords"], max_off_route_miles=MAX_OFF_ROUTE_MILES)

print(f"Stations projected. Total on route: {len(route_stations)}")

# Let's see the unique states and their projections
states_seen = {}
for s in route_stations:
    state = s['state']
    if state not in states_seen:
        states_seen[state] = {
            "dist_along_route": s["dist_along_route"],
            "off_route_miles": s["off_route_miles"],
            "count": 0
        }
    states_seen[state]['count'] += 1

print("\nStates projected onto the route:")
for state, data in states_seen.items():
    print(f"State {state}: dist_along={data['dist_along_route']:.1f}, off_route={data['off_route_miles']:.1f}, count={data['count']}")
