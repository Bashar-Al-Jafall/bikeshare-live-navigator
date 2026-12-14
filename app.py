"""Streamlit web app: live station map, station search and route planner.

Start with:
    streamlit run app.py

Set the environment variable BIKESHARE_FEED_DIR (e.g. tests/fixtures/live)
to use a saved feed instead of the live feed.

How the page works:
- The left column holds the inputs. It is a fragment: typing in a search box
  only reruns this column, so the map does not reload on every keystroke.
- A search stores its result in st.session_state and reruns the whole page,
  which then draws the result next to the map.
"""

from __future__ import annotations

import os
from pathlib import Path

import requests
import streamlit as st
from geopy.exc import GeopyError
from streamlit_folium import st_folium
from streamlit_searchbox import st_searchbox

from bikeshare_navigator import views
from bikeshare_navigator.design import ASPHALT, CONCRETE, SLATE
from bikeshare_navigator.feed import load_live_stations, load_stations_from_dir
from bikeshare_navigator.geocode import LocationNotFoundError
from bikeshare_navigator.mapview import overview_map, route_map, stations_map
from bikeshare_navigator.planner import plan_trip
from bikeshare_navigator.routing import make_router
from bikeshare_navigator.search import nearest_with_bikes, nearest_with_docks
from bikeshare_navigator.suggest import Place, make_autocomplete, resolve_place, suggest

FEED_DIR = os.getenv("BIKESHARE_FEED_DIR")
STYLESHEET = Path(__file__).parent / "assets" / "style.css"

ROUTE, BIKE, DOCK = "Plan a route", "Find a bike", "Find a dock"
TASK_ICONS = {ROUTE: ":material/route:", BIKE: ":material/pedal_bike:", DOCK: ":material/local_parking:"}
BUTTON_TEXT = {ROUTE: "Plan route", BIKE: "Find bikes", DOCK: "Find free docks"}
EXAMPLE = ("Union Station, Los Angeles", "Crypto.com Arena, Los Angeles")
MAP_HEIGHT = 620
# The search box runs in its own frame without the page font, so it falls back to a system font.
FONT_STACK = "Overpass, 'Segoe UI', system-ui, -apple-system, sans-serif"

SEARCHBOX_STYLE = {
    "searchbox": {
        "control": {"backgroundColor": CONCRETE, "border": "none", "boxShadow": "none",
                    "borderRadius": "6px", "minHeight": "42px", "fontFamily": FONT_STACK},
        "input": {"color": ASPHALT},
        "singleValue": {"color": ASPHALT},
        "placeholder": {"color": SLATE},
        "menuList": {"fontFamily": FONT_STACK},
        "option": {"color": ASPHALT, "backgroundColor": "#FFFFFF", "highlightColor": CONCRETE},
        "optionEmpty": "hidden",
    },
    "dropdown": {"fill": SLATE},
    "clear": {"icon": "cross", "clearable": "always", "stroke": SLATE},
}


# --- cached data sources ---------------------------------------------------------
# Streamlit reruns the script on every interaction. Caching keeps the live feed
# for 60 seconds and avoids repeated API calls for the same text.

@st.cache_data(ttl=60, show_spinner="Loading live station data")
def get_stations(feed_dir: str | None):
    return load_stations_from_dir(feed_dir) if feed_dir else load_live_stations()


@st.cache_resource
def get_router():
    return make_router()


@st.cache_resource
def get_autocomplete():
    return make_autocomplete()


@st.cache_data(ttl=3600, show_spinner=False)
def autocomplete_places(text: str) -> list[Place]:
    autocomplete = get_autocomplete()
    return autocomplete(text) if autocomplete else []


@st.cache_data(show_spinner=False)
def resolve(value: Place | str):
    return resolve_place(value)


def search_places(text: str) -> list[tuple[str, Place]]:
    """Called by the search boxes while the user types."""
    places = suggest(text, get_stations(FEED_DIR), autocomplete_places(text.strip()))
    return [(place.label, place) for place in places]


# --- searching ---------------------------------------------------------------------

def run_search(task: str, start, goal, k: int, electric: bool) -> None:
    """Resolve the inputs, search, and keep the result for the next page run."""
    st.session_state.pop("error", None)
    try:
        stations = get_stations(FEED_DIR)
        start_label, start_point = resolve(start)
        if task == ROUTE:
            goal_label, goal_point = resolve(goal)
            plan = plan_trip(stations, start_point, goal_point, get_router(), k, electric_only=electric)
            st.session_state.result = {
                "task": task, "plan": plan,
                "start": (start_label, start_point), "goal": (goal_label, goal_point),
            }
        else:
            if task == BIKE:
                matches = nearest_with_bikes(stations, *start_point, k, electric_only=electric)
            else:
                matches = nearest_with_docks(stations, *start_point, k)
            st.session_state.result = {"task": task, "matches": matches, "start": (start_label, start_point)}
    except LocationNotFoundError as error:
        st.session_state.error = f"{error}. Try a street address or pick one of the suggestions."
    except (requests.RequestException, GeopyError):
        st.session_state.error = "The live data or the address search is not reachable right now. Try again in a minute."


def run_example() -> None:
    run_search(ROUTE, Place(EXAMPLE[0]), Place(EXAMPLE[1]), k=3, electric=False)


def current_result(task: str):
    result = st.session_state.get("result")
    return result if result and result["task"] == task else None


# --- page parts ----------------------------------------------------------------------

def place_box(label: str, key: str):
    # The label is drawn by Streamlit (not inside the search box) so it uses the page font.
    with st.container(gap=None):
        st.html(f'<p class="field-label">{label}</p>')
        return _searchbox(key)


def _searchbox(key: str):
    return st_searchbox(
        search_places,
        key=key,
        placeholder="Address, place or station",
        default_use_searchterm=True,  # plain typed text is searched on submit
        edit_after_submit="option",
        debounce=300,
        rerun_scope="fragment",
        style_overrides=SEARCHBOX_STYLE,
    )


@st.fragment
def search_panel(task: str) -> None:
    if task == ROUTE:
        start = place_box("From", "start")
        goal = place_box("To", "goal")
    else:
        start, goal = place_box("Near", "near"), None

    if task == ROUTE:
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            electric = st.toggle("E-bikes only", key="ebike")
            with st.popover("Route options", type="tertiary", icon=":material/tune:"):
                k = st.slider("Stations compared near start and goal", 1, 5, 3, key="k_route")
    else:
        electric = st.toggle("E-bikes only", key="ebike") if task == BIKE else False
        k = st.slider("Number of stations", 1, 10, 3, key="k_find")

    if st.button(BUTTON_TEXT[task], type="primary", width="stretch"):
        if start is None or (task == ROUTE and goal is None):
            st.info("Type a start and a goal first." if task == ROUTE else "Type a place first.")
            return
        with st.spinner("Searching"):
            run_search(task, start, goal, k, electric)
        st.rerun()  # redraw the whole page with the new result


def result_panel(task: str) -> None:
    if "error" in st.session_state:
        st.error(st.session_state.error, icon=":material/error:")

    result = current_result(task)
    if result is None:
        if task == ROUTE:
            st.button("Show an example: Union Station to Crypto.com Arena", type="tertiary",
                      key="example", on_click=run_example)
        return

    if task == ROUTE:
        plan = result["plan"]
        st.html(views.route_html(plan, result["start"][0], result["goal"][0]))
        if plan.estimated:
            st.caption("Street routing is unavailable right now, so these times are straight-line estimates.")
    elif result["matches"]:
        st.html(views.station_list_html(result["matches"], "docks" if task == DOCK else "bikes"))
    else:
        st.info("No station has what you are looking for right now.")


def map_panel(task: str, stations) -> None:
    result = current_result(task)
    by = "docks" if task == DOCK else "bikes"
    modes = None
    if result is None:
        fmap, legend = overview_map(stations, by), by
    elif task == ROUTE:
        plan = result["plan"]
        fmap = route_map(plan, result["start"][1], result["goal"][1], stations)
        legend = "route"
        modes = {leg.mode for leg in plan.legs}
    else:
        fmap, legend = stations_map(result["matches"], result["start"][1], stations, by), by

    st_folium(fmap, height=MAP_HEIGHT, use_container_width=True, returned_objects=[], key="map")
    st.html(views.legend_html(legend, modes))


# --- page ------------------------------------------------------------------------------

st.set_page_config(page_title="Bike-Share Live Navigator", page_icon=":material/pedal_bike:", layout="wide")
st.html(f"<style>{STYLESHEET.read_text(encoding='utf-8')}{views.RACK_CSS}</style>")

try:
    all_stations = get_stations(FEED_DIR)
except requests.RequestException:
    st.error("The live station data cannot be loaded right now. Check your internet connection and reload the page.")
    st.stop()

st.html(
    '<header class="masthead">'
    '<h1 class="app-title">Bike-Share Live Navigator</h1>'
    '<p class="intro">Find a Metro bike, a free dock or the fastest way across Los Angeles on foot and by bike.</p>'
    f"{views.status_html(all_stations, saved_feed=bool(FEED_DIR))}"
    "</header>"
)

left, right = st.columns([5, 8], gap="large")
with left:
    task = st.segmented_control(
        "What do you want to do?",
        [ROUTE, BIKE, DOCK],
        default=ROUTE,
        required=True,
        format_func=lambda option: f"{TASK_ICONS[option]} {option}",
        label_visibility="collapsed",
        key="task",
        width="stretch",
    )
    search_panel(task)
    result_panel(task)
with right:
    map_panel(task, all_stations)

st.html(
    '<p class="footnote">Unofficial project, not affiliated with LA Metro. Station data from the '
    "Metro Bike Share GBFS feed, routes and suggestions from openrouteservice, "
    "map data © OpenStreetMap contributors.</p>"
)
