"""
Django settings for fuel_route project.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("SECRET_KEY", "django-insecure-change-me-in-production")

DEBUG = os.environ.get("DEBUG", "True") == "True"

ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "router",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "fuel_route.urls"

WSGI_APPLICATION = "fuel_route.wsgi.application"

# No database needed — all data is in-memory from the CSV
DATABASES = {}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
}

# OpenRouteService API Key
ORS_API_KEY = os.environ.get("ORS_API_KEY", "")

# Path to the fuel prices CSV (relative to BASE_DIR)
FUEL_PRICES_CSV = os.environ.get(
    "FUEL_PRICES_CSV",
    str(BASE_DIR / "fuel-prices-for-be-assessment - fuel-prices-for-be-assessment.csv"),
)

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True
