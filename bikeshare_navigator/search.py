"""Find the K nearest stations for renting or returning a bike.

Distances are great-circle distances ("as the crow flies") computed with
the haversine formula. Street distances follow later in the routing step;
for ranking nearby stations the straight-line distance is good enough.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass
from typing import Callable, Iterable

from bikeshare_navigator.feed import Station

EARTH_RADIUS_KM = 6371.0


@dataclass(frozen=True)
class Match:
    """A station together with its distance to the search position."""

    station: Station
    distance_km: float


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in kilometres."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def k_nearest(
    stations: Iterable[Station],
    lat: float,
    lon: float,
    k: int,
    condition: Callable[[Station], bool],
) -> list[Match]:
    """Return the k nearest stations that meet a condition, closest first.

    heapq.nsmallest keeps only the k best candidates while it walks through
    the list, so the full list never has to be sorted.
    If fewer than k stations meet the condition, all of them are returned.
    """
    if k < 1:
        raise ValueError("k must be at least 1")

    candidates = (
        Match(station, haversine_km(lat, lon, station.lat, station.lon))
        for station in stations
        if condition(station)
    )
    return heapq.nsmallest(k, candidates, key=lambda match: match.distance_km)


def has_bike(station: Station, electric_only: bool = False) -> bool:
    """A bike (or an e-bike, if requested) can be rented here right now."""
    available = station.electric_bikes if electric_only else station.bikes_available
    return station.is_renting and available > 0


def has_free_dock(station: Station) -> bool:
    """A bike can be returned here right now."""
    return station.is_returning and station.docks_available > 0


def nearest_with_bikes(
    stations: Iterable[Station], lat: float, lon: float, k: int, electric_only: bool = False
) -> list[Match]:
    """Question 1: the k nearest stations where a bike (or an e-bike) is available."""
    return k_nearest(stations, lat, lon, k, lambda station: has_bike(station, electric_only))


def nearest_with_docks(stations: Iterable[Station], lat: float, lon: float, k: int) -> list[Match]:
    """Question 2: the k nearest stations where a dock is free."""
    return k_nearest(stations, lat, lon, k, has_free_dock)
