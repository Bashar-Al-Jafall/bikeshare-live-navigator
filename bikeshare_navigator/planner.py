"""Question 3: plan a trip from A to B using only walking and Metro bikes.

A bike trip has three legs:
    walk to a station with a bike -> ride to a station with a free dock -> walk to the goal

Idea:
1. Take the k nearest stations with bikes around the start and the k nearest
   stations with free docks around the goal.
2. Rate all k x k pairs with the fast offline estimate and keep the best pair.
   This needs no API calls, which matters because the free API has a daily limit.
3. Route only the best pair with the real router (3 calls) and compare it with
   walking the whole way. The faster option is recommended.

With electric_only=True only stations with e-bikes are used for the pickup,
and the ride is routed with the e-bike profile.
"""

from __future__ import annotations

from dataclasses import dataclass

from bikeshare_navigator.feed import Station
from bikeshare_navigator.geocode import Point
from bikeshare_navigator.routing import Leg, StraightLineRouter
from bikeshare_navigator.search import nearest_with_bikes, nearest_with_docks

# Assumption: time to unlock the bike at the start and dock it at the end.
RENTAL_OVERHEAD_MIN = 2.0


@dataclass(frozen=True)
class TripPlan:
    mode: str  # "bike" or "walk"
    legs: list[Leg]
    walk_only: Leg
    pickup: Station | None = None
    dropoff: Station | None = None

    @property
    def total_duration_min(self) -> float:
        overhead = RENTAL_OVERHEAD_MIN if self.mode == "bike" else 0.0
        return sum(leg.duration_min for leg in self.legs) + overhead

    @property
    def total_distance_km(self) -> float:
        return sum(leg.distance_km for leg in self.legs)

    @property
    def minutes_saved(self) -> float:
        return self.walk_only.duration_min - self.total_duration_min

    @property
    def estimated(self) -> bool:
        """True if any part is based on the straight-line estimate."""
        return any(leg.estimated for leg in self.legs + [self.walk_only])

    def leg_descriptions(self) -> list[str]:
        """Short text for each leg, e.g. 'to 7th & Flower (5 bikes)'."""
        if self.mode == "walk":
            return ["to your goal"]
        return [
            f"to {self.pickup.name} ({self.pickup.bikes_available} bikes, {self.pickup.electric_bikes} electric)",
            f"to {self.dropoff.name} ({self.dropoff.docks_available} free docks)",
            "to your goal",
        ]


def position(station: Station) -> Point:
    return station.lat, station.lon


def bike_legs(
    router, origin: Point, pickup: Station, dropoff: Station, destination: Point, ride_mode: str = "bike"
) -> list[Leg]:
    return [
        router.route(origin, position(pickup), "foot"),
        router.route(position(pickup), position(dropoff), ride_mode),
        router.route(position(dropoff), destination, "foot"),
    ]


def best_station_pair(stations, origin: Point, destination: Point, k: int, electric_only: bool = False):
    """Choose pickup and drop-off station with the offline estimate."""
    estimate = StraightLineRouter()
    ride_mode = "ebike" if electric_only else "bike"
    pickups = nearest_with_bikes(stations, *origin, k, electric_only=electric_only)
    dropoffs = nearest_with_docks(stations, *destination, k)

    best_pair, best_minutes = None, float("inf")
    for pickup in pickups:
        for dropoff in dropoffs:
            if pickup.station.station_id == dropoff.station.station_id:
                continue  # renting and returning at the same station is no bike trip
            legs = bike_legs(estimate, origin, pickup.station, dropoff.station, destination, ride_mode)
            minutes = sum(leg.duration_min for leg in legs)
            if minutes < best_minutes:
                best_pair, best_minutes = (pickup.station, dropoff.station), minutes
    return best_pair


def plan_trip(
    stations: list[Station],
    origin: Point,
    destination: Point,
    router,
    k: int = 3,
    electric_only: bool = False,
) -> TripPlan:
    """Return the faster of 'walk the whole way' and 'walk + bike + walk'."""
    walk_only = router.route(origin, destination, "foot")
    walk_plan = TripPlan("walk", [walk_only], walk_only)

    pair = best_station_pair(stations, origin, destination, k, electric_only)
    if pair is None:
        return walk_plan

    pickup, dropoff = pair
    ride_mode = "ebike" if electric_only else "bike"
    legs = bike_legs(router, origin, pickup, dropoff, destination, ride_mode)
    bike_plan = TripPlan("bike", legs, walk_only, pickup, dropoff)

    if bike_plan.total_duration_min < walk_plan.total_duration_min:
        return bike_plan
    return walk_plan
