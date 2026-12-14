"""HTML snippets for the Streamlit app (styled in assets/style.css).

All text that comes from outside (station names from the feed, places typed
by the user) goes through html.escape before it is put into HTML.
"""

from __future__ import annotations

from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

from bikeshare_navigator.design import format_distance, format_minutes, whole_minutes
from bikeshare_navigator.feed import Station
from bikeshare_navigator.planner import RENTAL_OVERHEAD_MIN, TripPlan
from bikeshare_navigator.search import Match

LOS_ANGELES = ZoneInfo("America/Los_Angeles")
SHORT_WALK_KM = 0.03  # walks shorter than this are not listed as a step

# The rack is also drawn inside map popups, which cannot see the app's CSS.
RACK_CSS = """
.rack { display: flex; flex-wrap: wrap; gap: 2px; margin: 6px 0 4px; max-width: 100%; }
.slot { width: 7px; height: 14px; border-radius: 2px; box-sizing: border-box; }
.slot-bike { background: #1B7A43; }
.slot-ebike { background: #5B4BDB; }
.slot-free { background: #FFFFFF; border: 1.5px solid #D3D9D6; }
"""


def plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def bike_summary(station: Station) -> str:
    """'24 bikes, 4 electric' or 'No bikes'."""
    if station.bikes_available == 0:
        return "No bikes"
    text = plural(station.bikes_available, "bike")
    if station.electric_bikes:
        text += f", {station.electric_bikes} electric"
    return text


def dock_summary(station: Station) -> str:
    if station.docks_available == 0:
        return "No free docks"
    return plural(station.docks_available, "free dock")


def rack_html(station: Station) -> str:
    """The dock as a row of slots: e-bikes, classic bikes, then free docks."""
    slots = (
        ['<span class="slot slot-ebike"></span>'] * station.electric_bikes
        + ['<span class="slot slot-bike"></span>'] * station.classic_bikes
        + ['<span class="slot slot-free"></span>'] * station.docks_available
    )
    label = f"{bike_summary(station)}. {dock_summary(station)}."
    return f'<div class="rack" role="img" aria-label="{escape(label)}">{"".join(slots)}</div>'


def status_html(stations: list[Station], saved_feed: bool = False) -> str:
    """One sentence about the live data, shown under the title."""
    bikes = sum(s.bikes_available for s in stations)
    docks = sum(s.docks_available for s in stations)
    newest = max((s.last_reported for s in stations), default=0)

    source = "Saved data" if saved_feed else "Live data"
    sentence = f"{source}: {bikes:,} bikes and {docks:,} free docks at {len(stations)} stations"
    if newest:
        local = datetime.fromtimestamp(newest, tz=LOS_ANGELES)
        hour = local.strftime("%I:%M %p").lstrip("0")
        sentence += f", updated {hour} Los Angeles time"
    return f'<p class="status"><span class="live-dot" aria-hidden="true"></span>{escape(sentence)}.</p>'


def _stop(css_class: str, title: str, details: str = "") -> str:
    return f'<li class="stop {css_class}"><p class="stop-title">{title}</p>{details}</li>'


def _leg(css_class: str, text: str) -> str:
    return f'<li class="leg {css_class}">{escape(text)}</li>'


def route_html(plan: TripPlan, origin_label: str, destination_label: str) -> str:
    """The trip as a vertical line diagram, like a transit line map."""
    walk = plan.walk_only
    steps = [_stop("stop-start", escape(origin_label))]

    if plan.mode == "walk":
        headline = f'<span class="big">{whole_minutes(walk.duration_min)}</span> min on foot'
        note = "Walking is faster here than picking up and returning a bike."
        steps.append(_leg("leg-foot", f"Walk {format_distance(walk.distance_km)}, {format_minutes(walk.duration_min)}"))
    else:
        to_pickup, ride, to_goal = plan.legs
        electric = ride.mode == "ebike"
        vehicle = "e-bike" if electric else "bike"
        headline = f'<span class="big">{whole_minutes(plan.total_duration_min)}</span> min by {vehicle}'
        note = (
            f"{format_minutes(plan.minutes_saved)} faster than walking the whole way "
            f"({format_minutes(walk.duration_min)}). Includes {RENTAL_OVERHEAD_MIN:.0f} min to unlock and dock."
        )
        if to_pickup.distance_km >= SHORT_WALK_KM:
            steps.append(_leg("leg-foot", f"Walk {format_distance(to_pickup.distance_km)}, {format_minutes(to_pickup.duration_min)}"))
        article = "an" if electric else "a"
        station_class = "stop-station is-ebike" if electric else "stop-station"
        steps.append(_stop(
            station_class,
            f"Pick up {article} {vehicle} at {escape(plan.pickup.name)}",
            rack_html(plan.pickup) + f'<p class="stop-meta">{escape(bike_summary(plan.pickup))}</p>',
        ))
        steps.append(_leg("leg-ebike" if electric else "leg-bike",
                          f"Ride {format_distance(ride.distance_km)}, {format_minutes(ride.duration_min)}"))
        steps.append(_stop(
            station_class,
            f"Return it at {escape(plan.dropoff.name)}",
            f'<p class="stop-meta">{escape(dock_summary(plan.dropoff))}</p>',
        ))
        if to_goal.distance_km >= SHORT_WALK_KM:
            steps.append(_leg("leg-foot", f"Walk {format_distance(to_goal.distance_km)}, {format_minutes(to_goal.duration_min)}"))

    steps.append(_stop("stop-goal", escape(destination_label)))
    return (
        '<section class="trip">'
        f'<p class="trip-headline">{headline}</p>'
        f'<p class="trip-note">{escape(note)}</p>'
        f'<ol class="strip">{"".join(steps)}</ol>'
        "</section>"
    )


def station_list_html(matches: list[Match], looking_for: str) -> str:
    """Ranked stations for 'Find a bike' (looking_for='bikes') or 'Find a free dock'."""
    items = []
    for rank, match in enumerate(matches, start=1):
        s = match.station
        where = "Right here" if match.distance_km < 0.02 else f"{format_distance(match.distance_km)} away"
        first, second = (bike_summary(s), dock_summary(s))
        if looking_for == "docks":
            first, second = second, first
        items.append(
            "<li>"
            f'<span class="rank">{rank}</span>'
            '<div class="station-body">'
            f'<p class="station-name">{escape(s.name)}</p>'
            f'<p class="station-meta">{where}. {escape(first)}. {escape(second)}.</p>'
            f"{rack_html(s)}"
            "</div></li>"
        )
    return f'<ol class="station-list">{"".join(items)}</ol>'


def legend_html(kind: str, modes: set[str] | None = None) -> str:
    """Key for the map: availability dots ('bikes' or 'docks') or route lines ('route').

    For a route, ``modes`` limits the key to the ways of moving the trip uses.
    """
    if kind == "route":
        lines = [("foot", "Walk"), ("bike", "Bike"), ("ebike", "E-bike")]
        items = [
            (f'<span class="key-line key-{mode}"></span>', text)
            for mode, text in lines
            if modes is None or mode in modes
        ]
        items.append(('<span class="key-dot key-plenty key-faded"></span>', "Other stations"))
    else:
        noun = "bikes" if kind == "bikes" else "free docks"
        items = [
            ('<span class="key-dot key-plenty"></span>', f"3 or more {noun}"),
            ('<span class="key-dot key-few"></span>', f"1 or 2 {noun}"),
            ('<span class="key-dot key-none"></span>', f"No {noun}"),
        ]
    parts = "".join(f'<span class="key-item">{mark}{text}</span>' for mark, text in items)
    return f'<p class="legend">{parts}</p>'

