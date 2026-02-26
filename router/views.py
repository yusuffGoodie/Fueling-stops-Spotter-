"""
views.py — Route optimization API endpoint.

POST /api/route/
  Body: {"start": "...", "end": "..."}
  Returns: full route GeoJSON + optimal fuel stops + cost summary
"""
import logging
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from router.serializers import RouteRequestSerializer, FuelStopSerializer
from router.ors_client import get_route
from router.optimizer import find_optimal_fuel_stops
from router.data_loader import get_fuel_stations

logger = logging.getLogger(__name__)


class RouteView(APIView):
    """
    Compute the optimal fuel-stop plan for a driving route within the USA.

    ## Request
    ```json
    {
        "start": "New York, NY",
        "end": "Los Angeles, CA"
    }
    ```

    ## Response
    Returns route GeoJSON, ordered fuel stops with prices, and total fuel cost.

    ### Vehicle assumptions
    - Maximum range: **500 miles** per full tank
    - Fuel efficiency: **10 miles per gallon**
    - Fuel-up strategy: **cheapest station reachable** within the current tank range
    """

    def post(self, request):
        # 1. Validate input
        serializer = RouteRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        start = serializer.validated_data["start"]
        end = serializer.validated_data["end"]

        try:
            # 2. Geocode + get route from ORS (2-3 external API calls)
            route_data = get_route(start, end)

            # 3. Load fuel stations (from in-memory cache)
            stations = get_fuel_stations()

            # 4. Find optimal fuel stops (pure computation, no API calls)
            optimization = find_optimal_fuel_stops(
                stations,
                route_data["polyline_coords"],
            )

            # 5. Build response
            fuel_stops_data = FuelStopSerializer(
                optimization["fuel_stops"], many=True
            ).data

            response_data = {
                "start": start,
                "end": end,
                "start_label": route_data["start_label"],
                "end_label": route_data["end_label"],
                "total_distance_miles": optimization["total_distance_miles"],
                "total_fuel_gallons": optimization["total_fuel_gallons"],
                "total_fuel_cost_usd": optimization["total_fuel_cost_usd"],
                "num_fuel_stops": len(optimization["fuel_stops"]),
                "route": {
                    "type": "LineString",
                    "coordinates": route_data["polyline_coords"],
                },
                "fuel_stops": fuel_stops_data,
            }

            return Response(response_data, status=status.HTTP_200_OK)

        except ValueError as exc:
            logger.warning("Route computation error: %s", exc)
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as exc:
            logger.exception("Unexpected error computing route")
            return Response(
                {"error": "An unexpected error occurred. Please try again."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
