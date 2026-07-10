"""
Pydantic models used across the backend. These double as the API's request/
response schemas (FastAPI serializes them automatically) and as the shared
data shapes passed between services.
"""
from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel, Field


# ------------------------------
# Places & environment
# ------------------------------
class Weather(BaseModel):
    temperature_c: Optional[float] = None
    feels_like_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    precipitation_mm: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    condition: str = "Unknown"
    observed_at: Optional[str] = None


class PlaceInfo(BaseModel):
    query: str
    display_name: str
    lat: float
    lon: float
    place_type: str = "unknown"
    weather: Optional[Weather] = None
    elevation_m: Optional[float] = None


class POI(BaseModel):
    name: str
    lat: float
    lon: float
    category: str
    kind: str


# ------------------------------
# A weather/elevation sample taken partway along a route (NEW)
# ------------------------------
class EnrichmentPoint(BaseModel):
    segment_order: int
    lat: float
    lon: float
    elevation_m: Optional[float] = None
    weather: Optional[Weather] = None


# ------------------------------
# Segments
# ------------------------------
class Segment(BaseModel):
    order: int
    points: List[Tuple[float, float]]
    start: Tuple[float, float]
    end: Tuple[float, float]
    distance_km: float
    pois: List[POI] = Field(default_factory=list)
    greenery_score: int = 0
    poi_density: Dict[str, int] = Field(default_factory=dict)
    road_names: List[str] = Field(default_factory=list)
    highway_types: List[str] = Field(default_factory=list)
    road_type: str = "unknown"
    speed_limit: Optional[float] = None
    avg_speed_kmh: Optional[float] = None
    turn_count: int = 0
    duration_sec: float = 0.0
    traffic_signal_count: int = 0


class ElevationSummary(BaseModel):
    """Per-route terrain profile, derived from enrichment points."""
    total_ascent_m: float = 0.0
    total_descent_m: float = 0.0
    min_elevation_m: Optional[float] = None
    max_elevation_m: Optional[float] = None
    steep_segment_orders: List[int] = Field(default_factory=list)


class RouteData(BaseModel):
    index: int
    distance_km: float
    duration_min: float
    polyline: List[Tuple[float, float]]
    segments: List[Segment]
    enrichment_points: List[EnrichmentPoint] = Field(default_factory=list)
    elevation_summary: ElevationSummary = Field(default_factory=ElevationSummary)
    # NEW (Tier 1 & 2): which strategy produced this route, e.g. "default",
    # "avoid_highways", "scenic_waypoint", "fallback_no_motorway". Lets the
    # narrative and UI explain *why* a route exists, not just what it looks like.
    strategy: str = "default"


# ------------------------------
# Place Explorer (NEW - Tool 2)
# ------------------------------
class SourceLink(BaseModel):
    title: str
    url: str


class PlaceExplorerResponse(BaseModel):
    place: PlaceInfo
    boundary: List[Tuple[float, float]] = Field(default_factory=list)  # empty if Nominatim had no polygon
    pois: List[POI] = Field(default_factory=list)
    category_counts: Dict[str, int] = Field(default_factory=dict)
    web_summary: Optional[str] = None  # NEW: Tavily-sourced, current rather than static
    web_image_url: Optional[str] = None
    sources: List[SourceLink] = Field(default_factory=list)  # NEW: attribution for the web summary
    description: str
    poi_fetch_succeeded: bool = True
    web_search_succeeded: bool = True


# ------------------------------
# Orchestrator (NEW)
# ------------------------------
class ClassifyResponse(BaseModel):
    category: str  # "route" | "explore" | "general"


class GeneralAnswer(BaseModel):
    message: str


# ------------------------------
# API request / response
# ------------------------------
class PlanRequest(BaseModel):
    query: str = Field(..., description="Natural language route request, e.g. 'How do I get from Okhla to Gurugram?'")


class PlanResponse(BaseModel):
    origin: PlaceInfo
    destination: PlaceInfo
    routes: List[RouteData]
    all_pois: List[POI]
    narrative: str
    poi_fetch_succeeded: bool
    intent: str = "fastest"  # NEW (Tier 2): what the LLM classified the request as
