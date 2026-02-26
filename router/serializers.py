"""
serializers.py — DRF serializers for request validation and response documentation.
"""
from rest_framework import serializers


class RouteRequestSerializer(serializers.Serializer):
    start = serializers.CharField(
        max_length=200,
        help_text="Starting location within the USA (e.g., 'New York, NY')",
    )
    end = serializers.CharField(
        max_length=200,
        help_text="Destination location within the USA (e.g., 'Los Angeles, CA')",
    )

    def validate_start(self, value):
        if not value.strip():
            raise serializers.ValidationError("Start location cannot be blank.")
        return value.strip()

    def validate_end(self, value):
        if not value.strip():
            raise serializers.ValidationError("End location cannot be blank.")
        return value.strip()

    def validate(self, data):
        if data.get("start", "").lower() == data.get("end", "").lower():
            raise serializers.ValidationError(
                "Start and end locations must be different."
            )
        return data


class FuelStopSerializer(serializers.Serializer):
    order = serializers.IntegerField()
    name = serializers.CharField()
    address = serializers.CharField()
    city = serializers.CharField()
    state = serializers.CharField()
    price_per_gallon = serializers.FloatField(source="price")
    distance_from_start_miles = serializers.FloatField(source="dist_along_route")
    off_route_miles = serializers.FloatField()
    gallons_purchased = serializers.FloatField()
    cost_at_stop_usd = serializers.FloatField()
    coordinates = serializers.SerializerMethodField()

    def get_coordinates(self, obj):
        return {"lat": round(obj["lat"], 6), "lon": round(obj["lon"], 6)}


class RouteResponseSerializer(serializers.Serializer):
    start = serializers.CharField()
    end = serializers.CharField()
    start_label = serializers.CharField()
    end_label = serializers.CharField()
    total_distance_miles = serializers.FloatField()
    total_fuel_gallons = serializers.FloatField()
    total_fuel_cost_usd = serializers.FloatField()
    num_fuel_stops = serializers.IntegerField()
    route = serializers.DictField(
        help_text="GeoJSON LineString of the full driving route"
    )
    fuel_stops = FuelStopSerializer(many=True)
