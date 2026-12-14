"""Tests for views.py and design.py (HTML snippets and formatting)."""

import pytest

from bikeshare_navigator.design import availability, format_distance, format_minutes
from bikeshare_navigator.feed import Station
from bikeshare_navigator.planner import plan_trip
from bikeshare_navigator.routing import StraightLineRouter
from bikeshare_navigator.search import Match
from bikeshare_navigator.views import (
    legend_html,
    rack_html,
    route_html,
    station_list_html,
    status_html,
)

A = (34.000, -118.25)
B_FAR = (34.050, -118.25)


def make_station(station_id, lat, lon, name="Station", bikes=5, docks=3, electric=2, reported=0):
    return Station(station_id, name, lat, lon, bikes + docks, bikes, docks, True, True,
                   electric_bikes=electric, last_reported=reported)


# --- formatting ------------------------------------------------------------------

@pytest.mark.parametrize("count, level", [(0, "none"), (1, "few"), (2, "few"), (3, "plenty")])
def test_availability_levels(count, level):
    assert availability(count) == level


@pytest.mark.parametrize("km, text", [(0.134, "130 m"), (0.996, "1000 m"), (1.0, "1.0 km"), (3.84, "3.8 km")])
def test_format_distance(km, text):
    assert format_distance(km) == text


@pytest.mark.parametrize("minutes, text", [(0, "0 min"), (0.2, "1 min"), (13.6, "14 min")])
def test_format_minutes(minutes, text):
    assert format_minutes(minutes) == text


# --- rack ------------------------------------------------------------------------

def test_rack_has_one_slot_per_bike_and_free_dock():
    html = rack_html(make_station("s", *A, bikes=5, docks=3, electric=2))
    assert html.count("slot-ebike") == 2
    assert html.count("slot-bike") == 3
    assert html.count("slot-free") == 3
    assert 'aria-label="5 bikes, 2 electric. 3 free docks."' in html


def test_rack_text_for_an_empty_station():
    html = rack_html(make_station("s", *A, bikes=0, docks=1, electric=0))
    assert 'aria-label="No bikes. 1 free dock."' in html


# --- route -----------------------------------------------------------------------

def test_bike_route_lists_all_stops_in_order():
    stations = [make_station("a", 34.001, -118.25, "Pickup Place"), make_station("b", 34.049, -118.25, "Return Place")]
    plan = plan_trip(stations, A, B_FAR, StraightLineRouter())
    html = route_html(plan, "Home", "Office")

    order = ["Home", "Pick up a bike at Pickup Place", "Ride", "Return it at Return Place", "Office"]
    positions = [html.index(text) for text in order]
    assert positions == sorted(positions)
    assert "faster than walking" in html


def test_ebike_route_says_e_bike():
    stations = [make_station("a", 34.001, -118.25, electric=3), make_station("b", 34.049, -118.25)]
    plan = plan_trip(stations, A, B_FAR, StraightLineRouter(), electric_only=True)
    html = route_html(plan, "Home", "Office")
    assert "min by e-bike" in html and "Pick up an e-bike" in html and "leg-ebike" in html


def test_walk_route_explains_why():
    plan = plan_trip([], A, (34.002, -118.25), StraightLineRouter())
    html = route_html(plan, "Home", "Bakery")
    assert "min on foot" in html and "Walking is faster" in html


def test_route_escapes_user_text():
    plan = plan_trip([], A, (34.002, -118.25), StraightLineRouter())
    html = route_html(plan, "<b>Home</b>", "Bakery")
    assert "&lt;b&gt;Home&lt;/b&gt;" in html


# --- station list, legend, status --------------------------------------------------

def test_station_list_puts_docks_first_when_looking_for_docks():
    match = Match(make_station("s", *A, "Grand Park", bikes=4, docks=6, electric=0), 0.25)
    assert "250 m away. 6 free docks. 4 bikes." in station_list_html([match], "docks")
    assert "250 m away. 4 bikes. 6 free docks." in station_list_html([match], "bikes")


def test_legend_kinds():
    assert "3 or more bikes" in legend_html("bikes")
    assert "No free docks" in legend_html("docks")
    assert "E-bike" in legend_html("route")


def test_status_sentence_uses_los_angeles_time():
    # 1796983776 is 2026-12-11 10:09:36 UTC, which is 2:09 AM in Los Angeles.
    stations = [make_station("a", *A, bikes=5, docks=3, reported=1796983776),
                make_station("b", *B_FAR, bikes=1000, docks=0, reported=1796983000)]
    html = status_html(stations)
    assert "Live data: 1,005 bikes and 3 free docks at 2 stations, updated 2:09 AM Los Angeles time." in html
    assert "Saved data" in status_html(stations, saved_feed=True)


def test_route_legend_only_shows_used_modes():
    html = legend_html("route", modes={"foot", "bike"})
    assert "Bike" in html and "E-bike" not in html


def test_station_at_your_position_is_right_here():
    match = Match(make_station("s", *A, "Abbot Kinney & Cadiz", bikes=11, docks=8, electric=0), 0.0)
    assert "Right here. 8 free docks. 11 bikes." in station_list_html([match], "docks")
