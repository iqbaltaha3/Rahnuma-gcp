"""
Elevation lookups via Open-Meteo's free Elevation API (same provider as
weather, no key required). This is the piece that was previously missing
entirely — the app had no notion of terrain.

The API accepts many points in a single batched call, so we always fetch
in one request rather than one-per-point.
"""
from typing import List, Tuple
import requests
from config import OPEN_METEO_ELEVATION_URL


def fetch_elevations(points: List[Tuple[float, float]]) -> List[float]:
    """Given [(lat, lon), ...], return elevation in meters for each point,
    in the same order. A single batched HTTP call regardless of point count."""
    if not points:
        return []
    lats = ",".join(str(p[0]) for p in points)
    lons = ",".join(str(p[1]) for p in points)
    resp = requests.get(
        OPEN_METEO_ELEVATION_URL,
        params={"latitude": lats, "longitude": lons},
        timeout=15,
    )
    resp.raise_for_status()
    elevations = resp.json().get("elevation", [])
    if len(elevations) != len(points):
        raise RuntimeError("Elevation API returned a mismatched number of results.")
    return elevations
