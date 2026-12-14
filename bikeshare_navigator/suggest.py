"""Suggestions while typing a start, goal or position.

Three sources are combined:

1. Coordinates: "34.05, -118.25" is offered as it is.
2. Places and addresses from the OpenRouteService autocomplete (Pelias),
   limited to the Los Angeles area. It uses the same free API key as the
   routing and has its own daily limit, so results are cached by the app.
3. Bike stations from the live feed whose name or address matches the text.
   This needs no network at all.

Nominatim is deliberately NOT used here: its usage policy forbids
search-as-you-type. It is only used once, when a typed text is submitted
without picking a suggestion (see resolve_place).
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import requests
from dotenv import load_dotenv

from bikeshare_navigator.feed import Station
from bikeshare_navigator.geocode import LA_VIEWBOX, Point, geocode, parse_coordinates

# api.openrouteservice.org/geocode was moved to api.heigit.org/pelias/v1 in 2026.
AUTOCOMPLETE_URL = "https://api.heigit.org/pelias/v1/autocomplete"
DOWNTOWN_LA = (34.0505, -118.2500)  # results near Downtown are ranked first
TIMEOUT_SECONDS = 5
MIN_CHARS_FOR_API = 3


@dataclass(frozen=True)
class Place:
    """A suggestion. Without coordinates, the label is geocoded on submit."""

    label: str
    lat: float | None = None
    lon: float | None = None

    @property
    def point(self) -> Point | None:
        if self.lat is None or self.lon is None:
            return None
        return self.lat, self.lon


def coordinate_suggestion(text: str) -> list[Place]:
    point = parse_coordinates(text)
    if point is None:
        return []
    return [Place(f"{point[0]:.5f}, {point[1]:.5f}", *point)]


def station_suggestions(stations: list[Station], text: str, limit: int = 3) -> list[Place]:
    """Stations whose name or address contains every word of the text."""
    words = text.lower().split()
    if not words:
        return []

    matches = []
    for station in stations:
        haystack = f"{station.name} {station.address}".lower()
        if all(word in haystack for word in words):
            matches.append(Place(f"{station.name} (bike station)", station.lat, station.lon))
            if len(matches) == limit:
                break
    return matches


class PlaceAutocomplete:
    """Address and place suggestions from the OpenRouteService autocomplete."""

    def __init__(self, api_key: str, session: requests.Session | None = None):
        self.api_key = api_key
        self.session = session or requests.Session()

    def __call__(self, text: str, limit: int = 5) -> list[Place]:
        text = text.strip()
        if len(text) < MIN_CHARS_FOR_API:
            return []

        (max_lat, min_lon), (min_lat, max_lon) = LA_VIEWBOX
        params = {
            "text": text,
            "focus.point.lat": DOWNTOWN_LA[0],
            "focus.point.lon": DOWNTOWN_LA[1],
            "boundary.rect.min_lat": min_lat,
            "boundary.rect.max_lat": max_lat,
            "boundary.rect.min_lon": min_lon,
            "boundary.rect.max_lon": max_lon,
            "boundary.country": "USA",
        }
        try:
            response = self.session.get(
                AUTOCOMPLETE_URL,
                params=params,
                headers={"Authorization": self.api_key},
                timeout=TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            features = response.json()["features"]
        except (requests.RequestException, ValueError, KeyError):
            # Typing must never crash the app; the stations still give suggestions.
            return []

        places = []
        for feature in features[:limit]:
            lon, lat = feature["geometry"]["coordinates"]  # GeoJSON order: lon, lat
            label = feature["properties"].get("label", "").removesuffix(", USA")
            if label:
                places.append(Place(label, lat, lon))
        return places


def make_autocomplete(api_key: str | None = None) -> PlaceAutocomplete | None:
    """Autocomplete with ORS_API_KEY (also from .env), or None without a key."""
    if api_key is None:
        load_dotenv()
        api_key = os.getenv("ORS_API_KEY", "")
    return PlaceAutocomplete(api_key) if api_key else None


def suggest(text: str, stations: list[Station], places: list[Place]) -> list[Place]:
    """Combine all sources: coordinates, places, stations, then the plain text.

    ``places`` are the autocomplete results for ``text`` (passed in so the
    caller can cache the API calls). The typed text itself comes last, so a
    user can always search for exactly what they typed.
    """
    text = text.strip()
    if not text:
        return []

    coordinates = coordinate_suggestion(text)
    if coordinates:
        return coordinates

    combined = places + station_suggestions(stations, text)
    if not places:
        combined.append(Place(text))  # geocoded with Nominatim on submit

    unique, seen = [], set()
    for place in combined:
        if place.label not in seen:
            unique.append(place)
            seen.add(place.label)
    return unique


def resolve_place(value: Place | str, geocoder=None) -> tuple[str, Point]:
    """Turn a picked suggestion (or plain typed text) into (label, point)."""
    if isinstance(value, Place):
        if value.point is not None:
            return value.label, value.point
        value = value.label
    return value, geocode(value, geocoder=geocoder)
