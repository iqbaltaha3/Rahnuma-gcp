"""
Fetches driving routes from OSRM's public demo server.

Beyond the default "give me alternatives" call, this module supports two
extra ways of asking for a route, which is what makes Tier 1 (always >=2
routes) and Tier 2 (intent-aware routing) possible:

- `exclude`: ask OSRM to avoid a road class (e.g. "motorway") so the result
  is a genuinely different path, not a near-duplicate of the default.
- `waypoint`: force the route through an intermediate point (used for
  scenic/peaceful routing, where we bias through a quiet/green area).
"""
from typing import Dict, List, Optional, Tuple
import requests
from config import OSRM_URL


def _coords_str(*points: Tuple[float, float]) -> str:
    return ";".join(f"{lon},{lat}" for lat, lon in points)


def _parse_osrm_routes(data: dict) -> List[Dict]:
    routes = []
    for r in data["routes"]:
        polyline = [(lat, lon) for lon, lat in r["geometry"]["coordinates"]]
        steps = []
        for leg in r.get("legs", []):
            for s in leg.get("steps", []):
                intersections = s.get("intersections", [])
                classes = intersections[0].get("classes", []) if intersections else []
                steps.append({
                    "name": s.get("name", ""),
                    "distance": s.get("distance", 0),
                    "duration": s.get("duration", 0),
                    "speed": s.get("speed"),
                    "classes": classes,
                    "maneuver_type": s.get("maneuver", {}).get("type", ""),
                    "geometry": [(lat, lon) for lon, lat in s.get("geometry", {}).get("coordinates", [])],
                })
        routes.append({
            "polyline": polyline,
            "distance_km": r["distance"] / 1000,
            "duration_min": r["duration"] / 60,
            "steps": steps,
        })
    return routes


def get_routes(
    origin: Tuple[float, float],
    destination: Tuple[float, float],
    waypoint: Optional[Tuple[float, float]] = None,
    exclude: Optional[str] = None,
    alternatives: bool = True,
) -> List[Dict]:
    """Returns a list of raw route dicts: polyline, distance_km, duration_min, steps.

    waypoint: an intermediate point to force the route through.
    exclude: OSRM road classes to avoid, comma-separated (e.g. "motorway,trunk").
    """
    points = [origin, waypoint, destination] if waypoint else [origin, destination]
    coords = _coords_str(*points)

    params = {"overview": "full", "geometries": "geojson", "alternatives": str(alternatives).lower(), "steps": "true"}
    if exclude:
        params["exclude"] = exclude

    resp = requests.get(f"{OSRM_URL}/{coords}", params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != "Ok" or not data.get("routes"):
        raise ValueError("OSRM could not find a route between those points.")

    return _parse_osrm_routes(data)


def routes_are_duplicates(a: Dict, b: Dict, tolerance: float) -> bool:
    """Two routes count as the same if both distance and duration are within
    `tolerance` fraction of each other."""
    if a["distance_km"] == 0 or a["duration_min"] == 0:
        return False
    dist_diff = abs(a["distance_km"] - b["distance_km"]) / a["distance_km"]
    dur_diff = abs(a["duration_min"] - b["duration_min"]) / a["duration_min"]
    return dist_diff <= tolerance and dur_diff <= tolerance
