"""Compute walking and cycling legs between two points.

Two routers share the same method ``route(start, end, mode)``:

- OpenRouteServiceRouter: real street routes from openrouteservice.org
  (free API key, read from the environment variable ORS_API_KEY).
- StraightLineRouter: an offline estimate from the straight-line distance.

If the API key is missing or the service fails, the straight-line
estimate is used, so the program always gives an answer.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import requests
from dotenv import load_dotenv

from bikeshare_navigator.geocode import Point
from bikeshare_navigator.search import haversine_km

# api.openrouteservice.org was replaced by api.heigit.org in 2026.
ORS_URL = "https://api.heigit.org/openrouteservice/v2/directions/{profile}/geojson"
ORS_PROFILES = {"foot": "foot-walking", "bike": "cycling-regular", "ebike": "cycling-electric"}
TIMEOUT_SECONDS = 15

# Assumptions for the offline estimate:
# streets are rarely straight, so the straight line is stretched by 30 %.
DETOUR_FACTOR = 1.3
SPEED_KMH = {"foot": 5.0, "bike": 15.0, "ebike": 20.0}


@dataclass(frozen=True)
class Leg:
    """One part of a trip, either on foot or by bike."""

    mode: str  # "foot", "bike" or "ebike"
    start: Point
    end: Point
    distance_km: float
    duration_min: float
    geometry: list[Point]  # points of the path, for drawing on a map
    estimated: bool  # True if based on the straight-line estimate


class StraightLineRouter:
    """Offline estimate: straight-line distance x detour factor / speed."""

    name = "straight-line estimate"

    def route(self, start: Point, end: Point, mode: str) -> Leg:
        distance = haversine_km(*start, *end) * DETOUR_FACTOR
        duration = distance / SPEED_KMH[mode] * 60
        return Leg(mode, start, end, distance, duration, [start, end], estimated=True)


class OpenRouteServiceRouter:
    """Real street routes from the OpenRouteService directions API."""

    name = "openrouteservice"

    def __init__(self, api_key: str, session: requests.Session | None = None):
        self.api_key = api_key
        self.session = session or requests.Session()

    def route(self, start: Point, end: Point, mode: str) -> Leg:
        # Careful: GeoJSON and OpenRouteService expect (lon, lat), not (lat, lon).
        body = {"coordinates": [[start[1], start[0]], [end[1], end[0]]]}
        response = self.session.post(
            ORS_URL.format(profile=ORS_PROFILES[mode]),
            json=body,
            headers={"Authorization": self.api_key},
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()

        feature = response.json()["features"][0]
        summary = feature["properties"].get("summary", {})  # empty if start == end
        geometry = [(lat, lon) for lon, lat in feature["geometry"]["coordinates"]]
        return Leg(
            mode,
            start,
            end,
            distance_km=summary.get("distance", 0) / 1000,
            duration_min=summary.get("duration", 0) / 60,
            geometry=geometry,
            estimated=False,
        )


class FallbackRouter:
    """Try the primary router and use the fallback if it fails."""

    def __init__(self, primary, fallback):
        self.primary = primary
        self.fallback = fallback
        self.name = primary.name

    def route(self, start: Point, end: Point, mode: str) -> Leg:
        try:
            return self.primary.route(start, end, mode)
        except (requests.RequestException, KeyError, IndexError):
            # e.g. no internet, quota exceeded, or a point far away from any road
            return self.fallback.route(start, end, mode)


def make_router(api_key: str | None = None):
    """OpenRouteService if an API key is available, else the offline estimate.

    Without an argument the key is read from ORS_API_KEY (also from a .env file).
    """
    if api_key is None:
        load_dotenv()
        api_key = os.getenv("ORS_API_KEY", "")
    if api_key:
        return FallbackRouter(OpenRouteServiceRouter(api_key), StraightLineRouter())
    return StraightLineRouter()
