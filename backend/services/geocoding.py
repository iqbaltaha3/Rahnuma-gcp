"""Turns a place name into coordinates, using Nominatim (OpenStreetMap)."""
import requests
from config import NOMINATIM_URL
from models import PlaceInfo

USER_AGENT = "RouteMind/1.0 (learning project)"


def geocode(place: str) -> PlaceInfo:
    resp = requests.get(
        NOMINATIM_URL,
        params={"q": place, "format": "json", "limit": 1, "countrycodes": "in", "addressdetails": 1},
        headers={"User-Agent": USER_AGENT},
        timeout=10,
    )
    resp.raise_for_status()
    results = resp.json()
    if not results:
        raise ValueError(f"Could not geocode '{place}'. Try a more specific name.")
    r = results[0]
    return PlaceInfo(
        query=place,
        display_name=r.get("display_name", place),
        lat=float(r["lat"]),
        lon=float(r["lon"]),
        place_type=r.get("type", "unknown"),
    )
