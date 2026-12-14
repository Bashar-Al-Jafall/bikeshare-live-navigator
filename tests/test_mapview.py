"""Tests for mapview.py: the maps are rendered to HTML and checked for content."""

from bikeshare_navigator.design import CAUTION_AMBER, LANE_GREEN
from bikeshare_navigator.feed import Station
from bikeshare_navigator.mapview import network_center, overview_map, route_map, stations_map
from bikeshare_navigator.planner import plan_trip
from bikeshare_navigator.routing import StraightLineRouter
from bikeshare_navigator.search import Match

A = (34.000, -118.25)
B = (34.050, -118.25)


def make_station(station_id, lat, lon, name, bikes=5, docks=5, electric=2):
    return Station(station_id, name, lat, lon, bikes + docks, bikes, docks, True, True,
                   address="1 Test St", electric_bikes=electric)


def html_of(fmap) -> str:
    return fmap.get_root().render()


def test_bike_route_map_has_three_lines_with_casing_and_both_stations():
    stations = [make_station("a", *A, "Pickup Station"), make_station("b", *B, "Dropoff Station")]
    plan = plan_trip(stations, A, B, StraightLineRouter())
    html = html_of(route_map(plan, A, B))

    assert html.count("L.polyline(") == 6  # 3 legs, each with a white casing line
    assert "Pick up: Pickup Station" in html and "Return: Dropoff Station" in html
    assert "1 Test St" in html


def test_walk_route_map_has_one_line():
    plan = plan_trip([], A, (34.002, -118.25), StraightLineRouter())
    html = html_of(route_map(plan, A, (34.002, -118.25)))
    assert html.count("L.polyline(") == 2


def test_station_names_are_escaped():
    station = make_station("x", *A, "<script>alert(1)</script>")
    html = html_of(stations_map([Match(station, 0.1)], B))
    assert "&lt;script&gt;" in html
    assert "<script>alert(1)" not in html


def test_stations_map_numbers_the_results():
    matches = [Match(make_station(f"s{i}", 34.0 + i / 100, -118.25, f"Station {i}"), i / 10) for i in range(3)]
    html = html_of(stations_map(matches, A))
    assert "1. Station 0" in html and "3. Station 2" in html


def test_overview_colors_follow_availability():
    stations = [
        make_station("many", 34.00, -118.25, "Many", bikes=8),
        make_station("few", 34.01, -118.25, "Few", bikes=1, electric=0),
        make_station("empty", 34.02, -118.25, "Empty", bikes=0, electric=0),
    ]
    html = html_of(overview_map(stations, by="bikes"))
    assert html.count("L.circleMarker(") == 3
    assert LANE_GREEN in html and CAUTION_AMBER in html


def test_overview_by_docks_uses_free_docks():
    # 0 bikes but 9 free docks: green when looking for docks.
    station = make_station("docks", *A, "Docks", bikes=0, docks=9, electric=0)
    assert LANE_GREEN in html_of(overview_map([station], by="docks"))


def test_network_center_is_the_median_position():
    stations = [make_station(str(i), 34.0 + i, -118.0 - i, str(i)) for i in range(3)]
    assert network_center(stations) == (35.0, -119.0)
