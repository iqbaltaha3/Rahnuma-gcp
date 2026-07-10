"""Fetches points of interest along a route from Overpass (OpenStreetMap),
assigns each POI to the nearest segment, and derives greenery/density scores."""
import math
import time
from typing import List, Tuple
import requests
from config import (
    GREENERY_LEISURE_KINDS, GREENERY_NATURAL_KINDS, OVERPASS_URL,
    POI_ASSIGN_RADIUS_KM, POI_DENSITY_LABELS, POI_TAG_QUERIES,
)
from models import POI, Segment
from services.geo_utils import haversine_km

USER_AGENT = "RouteMind/1.0 (learning project)"


def _overpass_request(query: str, timeout: int = 120, retries: int = 3) -> dict:
    for attempt in range(retries + 1):
        try:
            resp = requests.post(
                OVERPASS_URL,
                data={"data": query},
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                timeout=timeout,
            )
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in (429, 504) and attempt < retries:
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError(f"Overpass returned HTTP {resp.status_code}: {resp.text[:300]}")
        except requests.Timeout:
            if attempt < retries:
                time.sleep(5 * (attempt + 1))
                continue
            raise
    raise RuntimeError("Overpass retries exhausted")


def fetch_pois_from_samples(sample_points: List[Tuple[float, float]], radius_km: float = POI_ASSIGN_RADIUS_KM) -> List[POI]:
    if not sample_points:
        return []
    radius_m = int(radius_km * 1000)
    clauses = []
    for lat, lon in sample_points:
        around = f"around:{radius_m},{lat},{lon}"
        for key, value_regex in POI_TAG_QUERIES:
            clauses.append(f'nwr["{key}"~"^({value_regex})$"]({around});')
    query = f'[out:json][timeout:90];({"".join(clauses)});out center;'

    data = _overpass_request(query, timeout=120)

    pois, seen = [], set()
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        category, kind = None, None
        for tag_key, _ in POI_TAG_QUERIES:
            if tag_key in tags:
                category, kind = tag_key, tags[tag_key]
                break
        if category is None:
            continue

        name = "Traffic signal" if category == "traffic_signals" else tags.get("name", "")
        if not name:
            continue

        if "lat" in el and "lon" in el:
            lat, lon = el["lat"], el["lon"]
        elif "center" in el:
            lat, lon = el["center"]["lat"], el["center"]["lon"]
        else:
            continue

        key = (round(lat, 5), round(lon, 5), name)
        if key in seen:
            continue
        seen.add(key)
        pois.append(POI(name=name, lat=lat, lon=lon, category=category, kind=kind))
    return pois


def assign_pois_to_segments(segments: List[Segment], pois: List[POI], max_distance_km: float = POI_ASSIGN_RADIUS_KM) -> None:
    for poi in pois:
        best_seg, best_dist = None, math.inf
        for seg in segments:
            for point in seg.points:
                d = haversine_km((poi.lat, poi.lon), point)
                if d < best_dist:
                    best_dist, best_seg = d, seg
        if best_seg is not None and best_dist <= max_distance_km:
            best_seg.pois.append(poi)
            if poi.category == "traffic_signals":
                best_seg.traffic_signal_count += 1
    for seg in segments:
        seg.pois.sort(key=lambda p: p.category)


def _matches_density_label(poi: POI, category: str, kinds) -> bool:
    if poi.category != category:
        return False
    return kinds is None or poi.kind in kinds


def compute_greenery_and_density(segments: List[Segment]) -> None:
    for seg in segments:
        score = 0
        for poi in seg.pois:
            if poi.category == "leisure" and poi.kind in GREENERY_LEISURE_KINDS:
                score += 1
            elif poi.category == "natural" and poi.kind in GREENERY_NATURAL_KINDS:
                score += 1
            elif poi.category == "waterway":
                score += 1
        seg.greenery_score = score
        seg.poi_density = {
            label: sum(1 for p in seg.pois if _matches_density_label(p, category, kinds))
            for label, (category, kinds) in POI_DENSITY_LABELS.items()
        }
