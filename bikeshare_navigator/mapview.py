"""Draw stations and trips on a map with folium.

Three maps are used by the app (and by main.py with --map):
- overview_map: every station as a dot colored by bikes (or free docks) right now
- stations_map: the K nearest stations as numbered pins around your position
- route_map:    a planned trip, one line per leg, other stations faded behind it

Station names come from an external feed, so they are HTML-escaped
before they are put into popups and tooltips.
"""

from __future__ import annotations

from html import escape
from statistics import median

import folium

from bikeshare_navigator.design import (
    ASPHALT, CAUTION_AMBER, CHARGE_VIOLET, CURB, LANE_GREEN, SLATE, WHITE, availability,
)
from bikeshare_navigator.feed import Station
from bikeshare_navigator.geocode import Point
from bikeshare_navigator.planner import TripPlan
from bikeshare_navigator.search import Match
from bikeshare_navigator.views import RACK_CSS, bike_summary, dock_summary, rack_html

# Standard OpenStreetMap tiles (no API key needed; CARTO's grey tiles need one
# since 2026). The CSS below turns them almost grey, so the live data stands out.
TILES = "OpenStreetMap"
OVERVIEW_ZOOM = 13

DOT_STYLE = {
    "plenty": {"radius": 6, "fill_color": LANE_GREEN, "color": WHITE, "weight": 1.5},
    "few": {"radius": 5, "fill_color": CAUTION_AMBER, "color": WHITE, "weight": 1.5},
    "none": {"radius": 4, "fill_color": WHITE, "color": SLATE, "weight": 2},
}
LEG_STYLE = {
    "foot": {"color": ASPHALT, "weight": 4, "dash_array": "1 9", "line_cap": "round"},
    "bike": {"color": LANE_GREEN, "weight": 6},
    "ebike": {"color": CHARGE_VIOLET, "weight": 6},
}
MODE_LABEL = {"foot": "Walk", "bike": "Ride", "ebike": "Ride (e-bike)"}

MAP_CSS = f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Overpass:wght@400;700&display=swap');
.leaflet-container {{ font-family: 'Overpass', sans-serif; }}
.leaflet-tile-pane {{ filter: grayscale(0.9) brightness(1.04) contrast(0.92); }}
.leaflet-control-attribution, .leaflet-control-scale-line {{ font-size: 11px; }}
.leaflet-tooltip, .leaflet-popup-content {{ color: {ASPHALT}; font-size: 13px; line-height: 1.35; }}
.leaflet-popup-content b {{ font-size: 14px; }}
.popup {{ min-width: 230px; }}
.map-label {{ font-weight: 700; border: 1px solid {CURB}; box-shadow: none; padding: 2px 7px; }}
.pin {{ box-sizing: border-box; border-radius: 50%; width: 100%; height: 100%; }}
.pin-start {{ background: {WHITE}; border: 4px solid {ASPHALT}; }}
.pin-goal {{ background: {ASPHALT}; border: 3px solid {WHITE}; box-shadow: 0 0 0 1.5px {ASPHALT}; }}
.pin-bike {{ background: {LANE_GREEN}; border: 3px solid {WHITE}; box-shadow: 0 0 0 1.5px {LANE_GREEN}; }}
.pin-ebike {{ background: {CHARGE_VIOLET}; border: 3px solid {WHITE}; box-shadow: 0 0 0 1.5px {CHARGE_VIOLET}; }}
.pin-rank {{ background: {WHITE}; border: 2px solid {ASPHALT}; color: {ASPHALT};
            font: 700 13px/20px 'Overpass', sans-serif; text-align: center; }}
{RACK_CSS}
</style>"""


# --- building blocks -----------------------------------------------------------

def _base_map(points: list[Point] | None = None, center: Point | None = None) -> folium.Map:
    fmap = folium.Map(location=center or points[0], zoom_start=OVERVIEW_ZOOM, tiles=TILES, control_scale=True)
    fmap.get_root().header.add_child(folium.Element(MAP_CSS))
    if points and len(points) > 1:
        lats = [p[0] for p in points]
        lons = [p[1] for p in points]
        fmap.fit_bounds([[min(lats), min(lons)], [max(lats), max(lons)]], padding=(40, 40))
    return fmap


def _pin(location: Point, css_class: str, tooltip: str, size: int = 20, text: str = "",
         permanent: bool = False, popup: folium.Popup | None = None) -> folium.Marker:
    icon = folium.DivIcon(
        html=f'<div class="pin {css_class}">{text}</div>',
        icon_size=(size, size),
        icon_anchor=(size // 2, size // 2),
    )
    if permanent:  # a fixed label next to the pin; "auto" puts it on the side facing the map centre
        label = folium.Tooltip(tooltip, permanent=True, sticky=False, direction="auto",
                               offset=(size // 2 + 2, 0), class_name="map-label")
    else:
        label = folium.Tooltip(tooltip)
    return folium.Marker(location, icon=icon, tooltip=label, popup=popup)


def station_popup(station: Station) -> folium.Popup:
    """Name, address and the live dock rack of one station."""
    address = f"<br>{escape(station.address)}" if station.address else ""
    html = (
        f"<b>{escape(station.name)}</b>{address}"
        f"{rack_html(station)}"
        f"{escape(bike_summary(station))}. {escape(dock_summary(station))}."
    )
    return folium.Popup(f'<div class="popup">{html}</div>', max_width=300)


def add_station_dots(fmap: folium.Map, stations: list[Station], by: str = "bikes", faded: bool = False) -> None:
    """One dot per station, colored by how many bikes (or free docks) it has."""
    for station in stations:
        count = station.bikes_available if by == "bikes" else station.docks_available
        style = DOT_STYLE[availability(count)]
        folium.CircleMarker(
            (station.lat, station.lon),
            tooltip=f"{escape(station.name)}: {escape(bike_summary(station))}, {escape(dock_summary(station))}",
            popup=station_popup(station),
            fill=True,
            fill_opacity=0.35 if faded else 0.95,
            opacity=0.35 if faded else 1,
            **style,
        ).add_to(fmap)


def network_center(stations: list[Station]) -> Point:
    """Median position of all stations: the middle of the network (Downtown LA)."""
    return median(s.lat for s in stations), median(s.lon for s in stations)


# --- the three maps ---------------------------------------------------------------

def overview_map(stations: list[Station], by: str = "bikes") -> folium.Map:
    """All stations, before anything is searched."""
    fmap = _base_map(center=network_center(stations))
    add_station_dots(fmap, stations, by)
    return fmap


def stations_map(matches: list[Match], position: Point, stations: list[Station] | None = None,
                 by: str = "bikes") -> folium.Map:
    """Your position and the K nearest stations as numbered pins."""
    fmap = _base_map([position] + [(m.station.lat, m.station.lon) for m in matches])
    if stations:
        add_station_dots(fmap, stations, by, faded=True)
    _pin(position, "pin-start", "Your position", size=18).add_to(fmap)

    for rank, match in enumerate(matches, start=1):
        s = match.station
        _pin(
            (s.lat, s.lon), "pin-rank", f"{rank}. {escape(s.name)}", size=24, text=str(rank),
            popup=station_popup(s),
        ).add_to(fmap)
    return fmap


def route_map(plan: TripPlan, origin: Point, destination: Point,
              stations: list[Station] | None = None) -> folium.Map:
    """A planned trip: dotted walks, a solid ride, pins for start, stations and goal."""
    points = [point for leg in plan.legs for point in leg.geometry] + [origin, destination]
    fmap = _base_map(points)
    if stations:
        add_station_dots(fmap, stations, "bikes", faded=True)

    for leg in plan.legs:
        style = LEG_STYLE[leg.mode]
        # A white casing under each line keeps it readable on top of streets.
        folium.PolyLine(leg.geometry, color=WHITE, weight=style["weight"] + 4, opacity=0.9).add_to(fmap)
        folium.PolyLine(
            leg.geometry,
            tooltip=f"{MODE_LABEL[leg.mode]}: {leg.distance_km:.1f} km, {leg.duration_min:.0f} min",
            **style,
        ).add_to(fmap)

    _pin(origin, "pin-start", "Start", size=18).add_to(fmap)
    _pin(destination, "pin-goal", "Goal", size=18).add_to(fmap)

    if plan.mode == "bike":
        pin_class = "pin-ebike" if plan.legs[1].mode == "ebike" else "pin-bike"
        _pin((plan.pickup.lat, plan.pickup.lon), pin_class, f"Pick up: {escape(plan.pickup.name)}",
             permanent=True, popup=station_popup(plan.pickup)).add_to(fmap)
        _pin((plan.dropoff.lat, plan.dropoff.lon), pin_class, f"Return: {escape(plan.dropoff.name)}",
             permanent=True, popup=station_popup(plan.dropoff)).add_to(fmap)
    return fmap
