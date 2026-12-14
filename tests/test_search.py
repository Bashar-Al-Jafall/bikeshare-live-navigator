"""Tests for search.py, based on the synthetic stations in tests/fixtures/.

Usable stations in the fixtures (test_004 and test_005 are dropped by the parser):
    test_001  7th & Flower     5 bikes, 15 docks
    test_002  Union Station    0 bikes, 30 docks
    test_003  Grand Park      15 bikes,  0 docks, not returning
    test_006  Pershing Square  4 bikes,  6 docks, not renting
"""

from pathlib import Path

import pytest

from bikeshare_navigator.feed import load_stations_from_dir
from bikeshare_navigator.search import (
    haversine_km,
    k_nearest,
    nearest_with_bikes,
    nearest_with_docks,
)

FIXTURES = Path(__file__).parent / "fixtures"
FLOWER = (34.04855, -118.25905)  # position of test_001


@pytest.fixture
def stations():
    return load_stations_from_dir(FIXTURES)


def ids(matches):
    return [m.station.station_id for m in matches]


# --- haversine ---------------------------------------------------------------

def test_distance_to_same_point_is_zero():
    assert haversine_km(*FLOWER, *FLOWER) == 0


def test_one_degree_latitude_is_about_111_km():
    assert haversine_km(34.0, -118.0, 35.0, -118.0) == pytest.approx(111.19, abs=0.01)


def test_distance_is_symmetric():
    a, b = (34.04855, -118.25905), (34.05661, -118.23721)
    assert haversine_km(*a, *b) == pytest.approx(haversine_km(*b, *a))


def test_distance_flower_to_union_station():
    # About 2.2 km in a straight line through Downtown LA.
    assert haversine_km(*FLOWER, 34.05661, -118.23721) == pytest.approx(2.2, abs=0.05)


# --- question 1: bikes -------------------------------------------------------

def test_bikes_only_from_stations_that_rent_and_have_bikes(stations):
    # test_002 has no bikes, test_006 does not rent.
    assert ids(nearest_with_bikes(stations, *FLOWER, k=10)) == ["test_001", "test_003"]


def test_bikes_returns_only_k_results(stations):
    assert ids(nearest_with_bikes(stations, *FLOWER, k=1)) == ["test_001"]


# --- question 2: docks -------------------------------------------------------

def test_docks_only_from_stations_that_return_and_have_docks(stations):
    # test_003 has no free dock and does not accept returns.
    assert ids(nearest_with_docks(stations, *FLOWER, k=10)) == ["test_001", "test_006", "test_002"]


def test_docks_sorted_by_distance(stations):
    distances = [m.distance_km for m in nearest_with_docks(stations, *FLOWER, k=10)]
    assert distances == sorted(distances)


# --- general -----------------------------------------------------------------

def test_k_must_be_positive(stations):
    with pytest.raises(ValueError):
        nearest_with_bikes(stations, *FLOWER, k=0)


def test_no_matching_station_gives_empty_list(stations):
    assert k_nearest(stations, *FLOWER, k=3, condition=lambda s: False) == []


# --- e-bikes -----------------------------------------------------------------

def test_ebike_search_only_returns_stations_with_ebikes(stations):
    # test_001 has 2 e-bikes; test_003 has only classic bikes; test_006 does not rent.
    assert ids(nearest_with_bikes(stations, *FLOWER, k=10, electric_only=True)) == ["test_001"]
