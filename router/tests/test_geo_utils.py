import unittest
from router.geo_utils import haversine, point_to_segment_distance, project_stations_onto_route

class GeoUtilsTests(unittest.TestCase):
    def test_haversine(self):
        # NYC to LA approx 2446 miles (great circle)
        nyc = (40.7128, -74.0060)
        la = (34.0522, -118.2437)
        dist = haversine(nyc[0], nyc[1], la[0], la[1])
        self.assertTrue(2400 < dist < 2500, f"Distance {dist} not in expected bounds")

    def test_point_to_segment(self):
        # Segment from (lat=0, lon=0) to (lat=0, lon=10)
        # Point at (lat=5, lon=5)
        dist, t = point_to_segment_distance(
            5.0, 5.0,  # px (lon), py (lat)
            0.0, 0.0,  # ax (lon), ay (lat)
            10.0, 0.0  # bx (lon), by (lat)
        )
        self.assertAlmostEqual(t, 0.5)
        # Distance from equator to lat=5 is 5 * 69 miles ~= 345 miles
        self.assertTrue(340 < dist < 350)

    def test_project_stations(self):
        route = [(0.0, 0.0), (10.0, 0.0)]  # (lon, lat) segment along equator
        stations = [
            {"name": "S1", "lat": 0.0, "lon": 5.0},     # exactly on route midpoint
            {"name": "S2", "lat": 1.0, "lon": 5.0},     # off route, ~69 mi
        ]
        enriched, total_dist = project_stations_onto_route(stations, route, max_off_route_miles=100)
        self.assertEqual(len(enriched), 2)
        
        # S1 should have 0 off-route distance
        s1 = next(s for s in enriched if s["name"] == "S1")
        self.assertAlmostEqual(s1["off_route_miles"], 0.0, places=2)
        self.assertTrue(s1["dist_along_route"] > 0)

if __name__ == '__main__':
    unittest.main()
