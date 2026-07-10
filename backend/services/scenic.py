"""
NEW (Tier 2): for a "scenic"/"peaceful" intent, we don't just hope OSRM's
default alternatives happen to be green - we actively look for a park,
garden, or water body near the origin-destination corridor and route the
OSRM request through it as a waypoint. This is what makes "peaceful" an
actual routing decision instead of a description applied after the fact.
"""
from typing import Optional, Tuple
import requests
from config import OVERPASS_URL, SCENIC_WAYPOINT_SEARCH_RADIUS_KM
from services.geo_utils import haversine_km

USER_AGENT = "RouteMind/1.0 (learning project)"

# Tags worth routing through for a "peaceful" journey.
QUIET_GREEN_QUERY = (
    'nwr["leisure"~"^(park|garden|nature_reserve)$"](around:{radius},{lat},{lon});'
    'nwr["natural"~"^(water|wood)$"](around:{radius},{lat},{lon});'
)


def _midpoint(a: Tuple[float, float], b: Tuple[float, float]) -> Tuple[float, float]:
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def find_quiet_waypoint(
    origin: Tuple[float, float], destination: Tuple[float, float],
    radius_km: float = SCENIC_WAYPOINT_SEARCH_RADIUS_KM,
) -> Optional[Tuple[float, float]]:
    """Looks for a park/garden/water body near the midpoint of the direct
    origin-destination line. Returns its (lat, lon), or None if nothing
    suitable is found nearby - the caller should fall back to plain OSRM
    alternatives in that case."""
    mid = _midpoint(origin, destination)
    radius_m = int(radius_km * 1000)
    query = f'[out:json][timeout:20];({QUIET_GREEN_QUERY.format(radius=radius_m, lat=mid[0], lon=mid[1])});out center 5;'

    try:
        resp = requests.post(
            OVERPASS_URL, data={"data": query},
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=20,
        )
        resp.raise_for_status()
        elements = resp.json().get("elements", [])
    except Exception:
        return None

    candidates = []
    for el in elements:
        if "lat" in el and "lon" in el:
            candidates.append((el["lat"], el["lon"]))
        elif "center" in el:
            candidates.append((el["center"]["lat"], el["center"]["lon"]))

    if not candidates:
        return None

    # Prefer the candidate closest to the direct line's midpoint - keeps the
    # detour small rather than picking whatever Overpass happened to list first.
    return min(candidates, key=lambda c: haversine_km(mid, c))
