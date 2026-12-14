"""Turn user input into coordinates.

The input can be plain coordinates ("34.0486, -118.2591") or an address
("Union Station, Los Angeles"). Addresses are looked up with Nominatim,
the free geocoder of OpenStreetMap. Its usage policy asks for a clear
user agent and at most one request per second.
"""

from __future__ import annotations

from geopy.geocoders import Nominatim

Point = tuple[float, float]  # (latitude, longitude)

USER_AGENT = "bikeshare-live-navigator (github.com/Bashar-Al-Jafall)"
TIMEOUT_SECONDS = 10

# Rough box around the Metro Bike Share area, so that "Union Station"
# is found in Los Angeles and not in another city.
LA_VIEWBOX = [(34.35, -118.70), (33.70, -118.10)]


class LocationNotFoundError(ValueError):
    """Raised when an address cannot be found."""


def parse_coordinates(text: str) -> Point | None:
    """Return (lat, lon) if the text is a coordinate pair, otherwise None."""
    parts = text.split(",")
    if len(parts) != 2:
        return None
    try:
        lat, lon = float(parts[0]), float(parts[1])
    except ValueError:
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def geocode(text: str, geocoder=None) -> Point:
    """Convert coordinates or an address into (lat, lon).

    The geocoder can be passed in, so tests can use a fake one
    instead of calling the real service.
    """
    coordinates = parse_coordinates(text)
    if coordinates is not None:
        return coordinates

    geocoder = geocoder or Nominatim(user_agent=USER_AGENT)
    location = geocoder.geocode(text, viewbox=LA_VIEWBOX, bounded=True, timeout=TIMEOUT_SECONDS)
    if location is None:
        raise LocationNotFoundError(f"Address not found in the Los Angeles area: {text!r}")
    return location.latitude, location.longitude
