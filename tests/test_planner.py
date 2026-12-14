"""Tests for planner.py with small hand-made station lists and the offline router."""

from bikeshare_navigator.feed import Station
from bikeshare_navigator.planner import RENTAL_OVERHEAD_MIN, plan_trip
from bikeshare_navigator.routing import StraightLineRouter

A = (34.000, -118.25)
B_FAR = (34.050, -118.25)   # about 5.6 km north of A
B_NEAR = (34.002, -118.25)  # about 220 m north of A


def make_station(station_id, lat, lon, bikes=5, docks=5):
    return Station(station_id, f"Station {station_id}", lat, lon, bikes + docks, bikes, docks, True, True)


class CountingRouter(StraightLineRouter):
    """Offline router that counts how often it is called."""

    def __init__(self):
        self.calls = 0

    def route(self, start, end, mode):
        self.calls += 1
        return super().route(start, end, mode)


def test_long_trip_recommends_bike():
    stations = [make_station("near_a", *A), make_station("near_b", *B_FAR)]
    plan = plan_trip(stations, A, B_FAR, StraightLineRouter())

    assert plan.mode == "bike"
    assert plan.pickup.station_id == "near_a"
    assert plan.dropoff.station_id == "near_b"
    assert [leg.mode for leg in plan.legs] == ["foot", "bike", "foot"]
    assert plan.total_duration_min < plan.walk_only.duration_min


def test_short_trip_recommends_walking():
    # The only bike is 1.1 km away, but the goal is only 220 m away.
    stations = [make_station("far_away", 34.010, -118.25), make_station("at_goal", *B_NEAR)]
    plan = plan_trip(stations, A, B_NEAR, StraightLineRouter())

    assert plan.mode == "walk"
    assert plan.pickup is None
    assert plan.legs == [plan.walk_only]


def test_no_bikes_means_walking():
    stations = [make_station("empty_a", *A, bikes=0), make_station("near_b", *B_FAR)]
    plan = plan_trip(stations, A, B_FAR, StraightLineRouter())
    assert plan.mode == "walk"


def test_no_free_dock_near_goal_uses_next_station_with_dock():
    stations = [
        make_station("near_a", *A),
        make_station("full_at_b", *B_FAR, docks=0),
        make_station("next_to_b", 34.045, -118.25),
    ]
    plan = plan_trip(stations, A, B_FAR, StraightLineRouter())
    assert plan.dropoff.station_id == "next_to_b"


def test_pickup_and_dropoff_are_never_the_same_station():
    # Only one station exists, so there is no real bike trip.
    plan = plan_trip([make_station("only_one", *A)], A, B_FAR, StraightLineRouter())
    assert plan.mode == "walk"


def test_bike_plan_includes_rental_overhead():
    stations = [make_station("near_a", *A), make_station("near_b", *B_FAR)]
    plan = plan_trip(stations, A, B_FAR, StraightLineRouter())
    legs_only = sum(leg.duration_min for leg in plan.legs)
    assert plan.total_duration_min == legs_only + RENTAL_OVERHEAD_MIN


def test_real_router_is_called_only_four_times():
    # 3 x 3 station pairs are rated offline; only walk-only + 3 legs use the router.
    stations = [make_station(f"a{i}", 34.000 + i * 0.001, -118.25) for i in range(3)]
    stations += [make_station(f"b{i}", 34.050 - i * 0.001, -118.25) for i in range(3)]
    router = CountingRouter()

    plan = plan_trip(stations, A, B_FAR, router, k=3)

    assert plan.mode == "bike"
    assert router.calls == 4


def test_ebike_trip_uses_ebike_profile_and_ebike_station():
    stations = [
        make_station("classic_only", *A),  # closest, but no e-bike
        Station("with_ebike", "E", 34.003, -118.25, 10, 5, 5, True, True, electric_bikes=2),
        make_station("near_b", *B_FAR),
    ]
    plan = plan_trip(stations, A, B_FAR, StraightLineRouter(), electric_only=True)

    assert plan.pickup.station_id == "with_ebike"
    assert plan.legs[1].mode == "ebike"


def test_ebike_is_faster_than_classic_bike_in_the_estimate():
    stations = [
        Station("a", "A", *A, 10, 5, 5, True, True, electric_bikes=5),
        make_station("b", *B_FAR),
    ]
    classic = plan_trip(stations, A, B_FAR, StraightLineRouter())
    electric = plan_trip(stations, A, B_FAR, StraightLineRouter(), electric_only=True)
    assert electric.total_duration_min < classic.total_duration_min


def test_minutes_saved_and_descriptions():
    stations = [make_station("near_a", *A), make_station("near_b", *B_FAR)]
    plan = plan_trip(stations, A, B_FAR, StraightLineRouter())

    assert plan.minutes_saved == plan.walk_only.duration_min - plan.total_duration_min
    assert len(plan.leg_descriptions()) == 3
    assert "Station near_a" in plan.leg_descriptions()[0]
