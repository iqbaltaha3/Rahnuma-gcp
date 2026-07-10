"""
NEW (Tool 2): Place Explorer. Given a place name, this turns the map into a
discovery layer - boundary polygon, POIs inside it, current web context via
Tavily search, and an LLM-written description synthesising all of it.

Kept as a single service module (rather than split further) since every
piece here - boundary, POIs, web search, description - exists to serve
exactly one output: PlaceExplorerResponse. Each fetch step is independently
best-effort; a missing boundary or failed web search degrades gracefully
rather than failing the whole request.
"""
import json
import re
from typing import List, Optional, Tuple

import requests

from config import EXPLORE_CATEGORY_LABELS, EXPLORE_POI_RADIUS_KM, GROQ_ANALYSIS_MODEL, GROQ_PARSE_MODEL
from models import PlaceExplorerResponse, PlaceInfo, SourceLink
from services import geocoding, pois, weather, web_search
from services.geocoding import USER_AGENT
from services.narrative import call_groq_chat

NOMINATIM_DETAILS_URL = "https://nominatim.openstreetmap.org/search"


# ------------------------------
# Step 0: pull the place name out of a free-text query
# ------------------------------
EXTRACT_PLACE_PROMPT = (
    "Extract the single place name the user wants to explore or learn about "
    "from their request. Return ONLY a JSON object: {\"place\": \"<name>\"}. "
    "Example: for 'tell me about Connaught Place', return {\"place\": \"Connaught Place\"}."
)

_FALLBACK_PLACE_PATTERN = re.compile(
    r"(?:about|explore|discover|near|in)\s+([A-Za-z0-9\s,]+)$", re.IGNORECASE
)


def extract_place_name(query: str) -> str:
    try:
        content = call_groq_chat(
            messages=[{"role": "system", "content": EXTRACT_PLACE_PROMPT}, {"role": "user", "content": query}],
            model=GROQ_PARSE_MODEL, timeout=20, json_mode=True, temperature=0,
        )
        place = json.loads(content).get("place")
        if place:
            return place.strip()
    except Exception:
        pass

    match = _FALLBACK_PLACE_PATTERN.search(query)
    if match:
        return match.group(1).strip()
    return query.strip()


# ------------------------------
# Step 2: boundary polygon (best-effort - not every place has one)
# ------------------------------
def fetch_boundary(place: str) -> List[Tuple[float, float]]:
    try:
        resp = requests.get(
            NOMINATIM_DETAILS_URL,
            params={"q": place, "format": "json", "polygon_geojson": 1, "limit": 1},
            headers={"User-Agent": USER_AGENT},
            timeout=10,
        )
        resp.raise_for_status()
        results = resp.json()
        if not results:
            return []
        geojson = results[0].get("geojson", {})
        geom_type = geojson.get("type")

        if geom_type == "Polygon":
            ring = geojson["coordinates"][0]
        elif geom_type == "MultiPolygon":
            # use the largest ring by point count as a simple proxy for "main" boundary
            ring = max((poly[0] for poly in geojson["coordinates"]), key=len)
        else:
            return []  # Point/LineString - no boundary to draw

        return [(lat, lon) for lon, lat in ring]
    except Exception:
        return []


# ------------------------------
# Step 4: current web context via Tavily (replaces the old static Wikipedia
# lookup - gives the description access to recent news/events, not just
# encyclopedic history)
# ------------------------------


# ------------------------------
# Step 5: LLM description synthesising everything above
# ------------------------------
DESCRIBE_SYSTEM_PROMPT = """\
You are a knowledgeable local guide describing a place to a curious visitor. \
You're given current web search results (may be absent), a breakdown of \
what's physically there today (POI category counts, notable named places), \
and current weather. Write a warm, informative description covering: what \
the place is known for, its character today, any recent/current developments \
worth mentioning, and 1-2 practical tips for visiting.

Rules:
- 3 short paragraphs max, plain prose, no headers or bullet points.
- Ground claims in the data given - do not invent facts not present.
- If web search data is missing, describe based on the POI/category data \
  alone and don't mention the absence of search data.
- Mention a few specific named places as evidence where relevant.
- Do not quote search results verbatim - synthesize in your own words.
"""


def _build_description_prompt(
    place: PlaceInfo, web_answer: Optional[str], web_results: List[web_search.SearchResult],
    category_counts: dict, notable_names: List[str],
) -> str:
    lines = [f"Place: {place.display_name}"]
    if web_answer:
        lines.append(f"Web search summary: {web_answer}")
    for r in web_results[:4]:
        if r.get("content"):
            lines.append(f"Source ({r.get('title', 'untitled')}): {r['content'][:300]}")
    if category_counts:
        counts_str = ", ".join(f"{EXPLORE_CATEGORY_LABELS.get(k, k)}: {v}" for k, v in category_counts.items())
        lines.append(f"What's nearby: {counts_str}")
    if notable_names:
        lines.append(f"Notable named places: {', '.join(notable_names[:10])}")
    if place.weather:
        lines.append(f"Current weather: {place.weather.condition}, {place.weather.temperature_c}C")
    return "\n".join(lines)


def generate_description(
    place: PlaceInfo, web_answer: Optional[str], web_results: List[web_search.SearchResult],
    category_counts: dict, notable_names: List[str],
) -> str:
    prompt = _build_description_prompt(place, web_answer, web_results, category_counts, notable_names)
    try:
        return call_groq_chat(
            messages=[{"role": "system", "content": DESCRIBE_SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
            model=GROQ_ANALYSIS_MODEL, timeout=60, json_mode=False, temperature=0.6,
        )
    except Exception as e:
        return f"(Could not generate a description: {e})"


# ------------------------------
# Orchestration
# ------------------------------
def explore_place(query: str) -> PlaceExplorerResponse:
    place_name = extract_place_name(query)
    place = geocoding.geocode(place_name)

    try:
        place.weather = weather.fetch_weather(place.lat, place.lon)
    except Exception:
        pass

    boundary = fetch_boundary(place_name)

    poi_ok = True
    try:
        place_pois = pois.fetch_pois_from_samples([(place.lat, place.lon)], radius_km=EXPLORE_POI_RADIUS_KM)
    except Exception:
        place_pois, poi_ok = [], False

    category_counts: dict = {}
    for poi in place_pois:
        category_counts[poi.category] = category_counts.get(poi.category, 0) + 1

    notable_names = [p.name for p in place_pois if p.category != "traffic_signals"][:15]

    web_answer, web_results, web_image = web_search.search_place(place_name)
    web_ok = bool(web_answer or web_results)
    description = generate_description(place, web_answer, web_results, category_counts, notable_names)
    sources = [SourceLink(title=r["title"] or r["url"], url=r["url"]) for r in web_results if r.get("url")]

    return PlaceExplorerResponse(
        place=place,
        boundary=boundary,
        pois=place_pois,
        category_counts=category_counts,
        web_summary=web_answer,
        web_image_url=web_image,
        sources=sources,
        description=description,
        poi_fetch_succeeded=poi_ok,
        web_search_succeeded=web_ok,
    )
