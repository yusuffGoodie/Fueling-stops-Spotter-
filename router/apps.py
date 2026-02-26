"""
apps.py — AppConfig for the router app.
Pre-loads fuel station data at startup so first request is fast.
"""
from django.apps import AppConfig


class RouterConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "router"

    def ready(self):
        """Pre-load CSV data into memory when Django starts."""
        try:
            from router.data_loader import get_fuel_stations
            stations = get_fuel_stations()
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning(
                "Could not pre-load fuel station data: %s", exc
            )
