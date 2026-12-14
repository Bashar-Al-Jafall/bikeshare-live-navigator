"""Tests for routing.py. A fake HTTP session replaces OpenRouteService."""

import pytest
import requests

from bikeshare_navigator.routing import (
    DETOUR_FACTOR,
    FallbackRouter,
    OpenRouteServiceRouter,
    StraightLineRouter,
    make_router,
)

START = (34.0, -118.25)
END = (34.01, -118.24)

ORS_ANSWER = {
    "features": [{
        "properties": {"summary": {"distance": 1234.0, "duration": 600.0}},
        "geometry": {"coordinates": [[-118.25, 34.0], [-118.245, 34.005], [-118.24, 34.01]]},
    }]
}


class FakeResponse:
    def __init__(self, data, status=200):
        self.data, self.status = data, status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(f"status {self.status}")

    def json(self):
        return self.data


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.requests = []

    def post(self, url, json, headers, timeout):
        self.requests.append({"url": url, "json": json, "headers": headers})
        return self.response


class BrokenRouter:
    name = "broken"

    def route(self, start, end, mode):
        raise requests.ConnectionError("no internet")


# --- straight-line estimate --------------------------------------------------

def test_straight_line_uses_detour_factor_and_speed():
    leg = StraightLineRouter().route((34.0, -118.0), (35.0, -118.0), "foot")
    assert leg.distance_km == pytest.approx(111.19 * DETOUR_FACTOR, abs=0.05)
    assert leg.duration_min == pytest.approx(leg.distance_km / 5.0 * 60)
    assert leg.estimated is True


def test_bike_is_three_times_faster_than_walking_in_the_estimate():
    router = StraightLineRouter()
    walk = router.route(START, END, "foot")
    bike = router.route(START, END, "bike")
    assert walk.duration_min == pytest.approx(3 * bike.duration_min)


# --- OpenRouteService --------------------------------------------------------

def test_ors_request_uses_lon_lat_order_and_profile():
    session = FakeSession(FakeResponse(ORS_ANSWER))
    OpenRouteServiceRouter("my-key", session).route(START, END, "foot")

    sent = session.requests[0]
    assert sent["json"]["coordinates"] == [[-118.25, 34.0], [-118.24, 34.01]]
    assert "foot-walking" in sent["url"]
    assert sent["headers"]["Authorization"] == "my-key"


def test_ors_answer_is_converted_to_km_minutes_and_lat_lon():
    session = FakeSession(FakeResponse(ORS_ANSWER))
    leg = OpenRouteServiceRouter("my-key", session).route(START, END, "bike")

    assert leg.distance_km == pytest.approx(1.234)
    assert leg.duration_min == pytest.approx(10.0)
    assert leg.geometry[0] == (34.0, -118.25)
    assert leg.estimated is False


def test_ors_empty_summary_means_zero_distance():
    answer = {"features": [{"properties": {"summary": {}}, "geometry": {"coordinates": [[-118.25, 34.0]]}}]}
    leg = OpenRouteServiceRouter("k", FakeSession(FakeResponse(answer))).route(START, START, "foot")
    assert leg.distance_km == 0 and leg.duration_min == 0


# --- fallback and setup ------------------------------------------------------

def test_fallback_on_connection_error():
    leg = FallbackRouter(BrokenRouter(), StraightLineRouter()).route(START, END, "foot")
    assert leg.estimated is True


def test_fallback_on_http_error():
    failing = OpenRouteServiceRouter("bad-key", FakeSession(FakeResponse({}, status=403)))
    leg = FallbackRouter(failing, StraightLineRouter()).route(START, END, "foot")
    assert leg.estimated is True


def test_make_router_without_key_gives_estimate():
    assert isinstance(make_router(api_key=""), StraightLineRouter)


def test_make_router_with_key_uses_openrouteservice():
    router = make_router(api_key="abc")
    assert isinstance(router, FallbackRouter)
    assert router.name == "openrouteservice"
