"""Colors and small formatting helpers shared by the map and the app.

Palette idea: street materials of Los Angeles.
- asphalt for text and walking paths, concrete and curb for surfaces and lines
- bike-lane green for bikes, violet for e-bikes, amber for "only a few left"
The three data colors were checked for color-vision deficiencies
(OKLab distance under protan/deutan simulation >= 12).
"""

ASPHALT = "#1F2A30"
SLATE = "#5A6B64"
CONCRETE = "#EEF1EF"
CURB = "#D3D9D6"
LANE_GREEN = "#1B7A43"
CHARGE_VIOLET = "#5B4BDB"
CAUTION_AMBER = "#C98A00"
WHITE = "#FFFFFF"

FEW_LIMIT = 2  # 1 or 2 bikes (or docks) count as "few"


def availability(count: int) -> str:
    """'none', 'few' or 'plenty' for a number of bikes or free docks."""
    if count <= 0:
        return "none"
    if count <= FEW_LIMIT:
        return "few"
    return "plenty"


def format_distance(km: float) -> str:
    """350 m below one kilometre, otherwise 1.4 km."""
    if km < 1:
        return f"{round(km * 1000, -1):.0f} m"
    return f"{km:.1f} km"


def whole_minutes(minutes: float) -> int:
    """Round to whole minutes; anything above zero counts as at least 1."""
    if minutes <= 0:
        return 0
    return max(1, round(minutes))


def format_minutes(minutes: float) -> str:
    return f"{whole_minutes(minutes)} min"
