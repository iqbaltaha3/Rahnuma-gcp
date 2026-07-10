"""
All constants and settings live here. Nothing else in the backend should
hardcode a URL, threshold, or magic number — import it from here instead.
"""
import os

# ------------------------------
# External API endpoints (all free, no keys required except Groq)
# ------------------------------
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OPEN_METEO_WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_PARSE_MODEL = "openai/gpt-oss-20b"       # small/fast — origin/destination extraction
GROQ_ANALYSIS_MODEL = "openai/gpt-oss-120b"   # larger — route comparison narrative


def get_groq_api_key() -> str:
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY environment variable is not set.")
    return key


# ------------------------------
# Segmentation
# ------------------------------
TARGET_SEGMENTS = 30
MIN_SEGMENT_KM = 1
MAX_SEGMENT_KM = 5.0

# ------------------------------
# POI sampling / assignment
# ------------------------------
POI_SAMPLE_SPACING_KM = 2.0
POI_MAX_SAMPLES = 25
POI_ASSIGN_RADIUS_KM = 1.0

POI_TAG_QUERIES = [
    ("amenity", ".*"),
    ("shop", ".*"),
    ("tourism", ".*"),
    ("leisure", ".*"),
    ("historic", ".*"),
    ("railway", "station|halt"),
    ("natural", "water|peak|spring|beach|wood"),
    ("waterway", "waterfall|dam|river|stream|canal"),
    ("man_made", "bridge|tower|lighthouse|pier"),
    ("aeroway", "aerodrome"),
    ("public_transport", "station"),
    ("landuse", "cemetery"),
    ("traffic_signals", ".*"),
]

GREENERY_LEISURE_KINDS = {"park", "garden", "nature_reserve", "playground"}
GREENERY_NATURAL_KINDS = {"wood", "water"}

POI_DENSITY_LABELS = {
    "Restaurants & cafes": ("amenity", {"restaurant", "cafe", "fast_food"}),
    "Schools": ("amenity", {"school", "kindergarten"}),
    "Hospitals & clinics": ("amenity", {"hospital", "clinic", "doctors"}),
    "Places of worship": ("amenity", {"place_of_worship"}),
    "Parks": ("leisure", {"park", "garden"}),
    "Hotels": ("tourism", {"hotel", "guest_house", "hostel"}),
    "Shops": ("shop", None),  # None = any kind counts
}

TURN_TYPES = {"turn", "right", "left", "u-turn", "fork", "merge", "depart", "arrive"}

ROAD_CLASS_MAP = {
    "motorway": "Motorway",
    "trunk": "Trunk road",
    "primary": "Primary road",
    "secondary": "Secondary road",
    "tertiary": "Tertiary road",
    "residential": "Residential street",
    "living_street": "Living street",
    "service": "Service road",
    "unclassified": "Unclassified road",
}

# ------------------------------
# Route intent & alternative-route strategy (NEW - Tier 1 & Tier 2)
# ------------------------------
# Tier 1: if OSRM returns fewer than this many routes, force a genuinely
# different one by excluding motorways/trunk roads.
MIN_ROUTES_GUARANTEED = 2
FALLBACK_EXCLUDE = "motorway"

# Tier 2: LLM-classified intents and the OSRM strategy each maps to.
# "scenic"/"peaceful" bias via a quiet/green waypoint (see services/scenic.py);
# the rest map directly to OSRM's `exclude` parameter.
INTENT_LABELS = ["fastest", "scenic", "avoid_highways", "avoid_traffic_signals"]

INTENT_EXCLUDE_MAP = {
    "avoid_highways": "motorway,trunk",
}

# Two routes are treated as duplicates if both distance and duration are
# within this fraction of each other (used to dedupe alternatives).
ROUTE_DEDUPE_TOLERANCE = 0.02

# How far off the direct origin-destination line (as a fraction of total
# distance) we'll search for a quiet/green waypoint to route through.
SCENIC_WAYPOINT_SEARCH_RADIUS_KM = 3.0

# ------------------------------
# Place Explorer (NEW - Tool 2)
# ------------------------------
TAVILY_SEARCH_URL = "https://api.tavily.com/search"
EXPLORE_POI_RADIUS_KM = 1.5
EXPLORE_CATEGORY_LABELS = {
    "amenity": "Amenities", "shop": "Shops", "tourism": "Tourist spots",
    "leisure": "Leisure & parks", "historic": "Historic sites", "railway": "Transit",
    "natural": "Natural features", "waterway": "Waterways", "man_made": "Landmarks",
    "aeroway": "Airports", "public_transport": "Transit", "landuse": "Land use",
    "traffic_signals": "Traffic signals",
}


def get_tavily_api_key() -> str:
    key = os.environ.get("TAVILY_API_KEY")
    if not key:
        raise RuntimeError("TAVILY_API_KEY environment variable is not set.")
    return key

# ------------------------------
# Elevation & weather-along-route enrichment (NEW)
# ------------------------------
# Every Nth segment (by order) gets a weather + elevation sample, in addition
# to the origin and destination which are always sampled. Fixed default —
# not user-adjustable.
ENRICHMENT_EVERY_N_SEGMENTS = 5

# A gradient steeper than this (% grade) between two consecutive enrichment
# points is flagged as "steep" in the route summary handed to the LLM.
STEEP_GRADE_PERCENT_THRESHOLD = 5.0

# ------------------------------
# Display / UI-agnostic labels (used by narrative + frontend)
# ------------------------------
ROUTE_COLOR_NAMES = ["blue", "orange", "green"]
ROUTE_COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c"]

POI_CATEGORY_COLORS = {
    "amenity": "#d62728",
    "shop": "#e377c2",
    "tourism": "#1f77b4",
    "leisure": "#2ca02c",
    "historic": "#8c564b",
    "railway": "#7f7f7f",
    "natural": "#17becf",
    "waterway": "#0b5394",
    "man_made": "#ff7f0e",
    "aeroway": "#9467bd",
    "public_transport": "#7f7f7f",
    "landuse": "#8c564b",
    "traffic_signals": "#d62728",
}
