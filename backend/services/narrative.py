"""Talks to Groq: (1) extracts origin/destination from a free-text query,
(2) writes the human narrative comparing route alternatives."""
import json
import re
from typing import Tuple
import requests
from config import GROQ_ANALYSIS_MODEL, GROQ_API_URL, GROQ_PARSE_MODEL, ROUTE_COLOR_NAMES, get_groq_api_key
from models import PlaceInfo, POI, RouteData
from config import POI_DENSITY_LABELS


def call_groq_chat(messages: list, model: str, timeout: int = 30, json_mode: bool = False, temperature: float = 0.3) -> str:
    payload = {"model": model, "messages": messages, "temperature": temperature}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    resp = requests.post(
        GROQ_API_URL,
        headers={"Authorization": f"Bearer {get_groq_api_key()}", "Content-Type": "application/json"},
        json=payload,
        timeout=timeout,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Groq API returned HTTP {resp.status_code}: {resp.text[:300]}")
    data = resp.json()
    choices = data.get("choices", [])
    if not choices:
        raise RuntimeError(f"Groq API returned no choices: {data}")
    content = choices[0].get("message", {}).get("content")
    if not content:
        raise RuntimeError(f"Groq API returned an empty response: {data}")
    return content


# ------------------------------
# Query parsing
# ------------------------------
PARSE_SYSTEM_PROMPT = (
    "You are a route planning assistant. Extract the origin and destination "
    "from the user's query. Return ONLY a JSON object with keys 'origin' and "
    "'destination'. Example: {\"origin\": \"Prayagraj Junction\", \"destination\": "
    "\"Triveni Sangam\"}. If either is missing, set to null."
)

_FALLBACK_PATTERN = re.compile(r"(?:from|start|origin)\s+([^,;]+?)\s+(?:to|destination|end)\s+([^,;]+)", re.IGNORECASE)


def parse_query(query: str) -> Tuple[str, str]:
    try:
        content = call_groq_chat(
            messages=[{"role": "system", "content": PARSE_SYSTEM_PROMPT}, {"role": "user", "content": f"User query: {query}"}],
            model=GROQ_PARSE_MODEL, timeout=30, json_mode=True, temperature=0,
        )
        parsed = json.loads(content)
        origin, destination = parsed.get("origin"), parsed.get("destination")
        if origin and destination:
            return origin, destination
    except Exception:
        pass

    match = _FALLBACK_PATTERN.search(query)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    raise ValueError("Could not parse origin/destination from query. Please rephrase.")


# ------------------------------
# Route comparison narrative
# ------------------------------
COMPARE_SYSTEM_PROMPT = """\
You are a friend comparing a few driving routes for the driver. You have data on each route: distance, time, terrain, weather along the way, how it was chosen (default/fastest, avoiding highways, or biased through a quiet/green waypoint for a scenic feel), and a breakdown of what each stretch is like (busy/commercial, quiet/green, or empty). Your job is to give an honest, human verdict: which route best matches what the driver asked for, and why.

Rules:
- Speak directly to the driver, casual and warm.
- The driver's underlying intent is given to you - weigh your recommendation toward it, but stay honest about trade-offs (e.g. a scenic route being longer).
- Compare the routes in 2-3 short paragraphs. Highlight trade-offs: time vs pleasantness, busy vs quiet, flat vs hilly, dry vs rainy stretches.
- Give a clear recommendation at the end.
- Do not list every segment or enumerate every POI - summarise the character of each route.
- Use specific POI names as evidence to support your comparison.
- Mention elevation/terrain and weather-along-the-route only where they meaningfully differ between routes or matter for the trip.
- Do not invent facts not in the data. Only discuss the routes provided.
- Refer to routes by color ("the blue route"), not "Route 1".
- Keep it under 300 words, plain prose.
"""

STRATEGY_DESCRIPTIONS = {
    "default": "OSRM's standard fastest/alternative route",
    "scenic_waypoint": "deliberately routed through a nearby park/green/water area for a quieter, more scenic drive",
    "avoid_highways": "deliberately routed avoiding highways/motorways",
    "avoid_traffic_signals": "deliberately routed to minimize traffic signals where possible",
    "fallback_no_motorway": "an alternate path avoiding motorways, generated because only one route was otherwise available",
}


def _build_comparison_prompt(origin: PlaceInfo, destination: PlaceInfo, routes: list[RouteData], query: str, poi_ok: bool, intent: str = "fastest") -> str:
    lines = [
        f"Original query: {query}",
        f"Classified intent: {intent}",
        f"TRIP: {origin.display_name} -> {destination.display_name}",
    ]
    if origin.weather:
        lines.append(f"Current weather at origin: {origin.weather.condition}, {origin.weather.temperature_c}C")
    if not poi_ok:
        lines.append("Note: POI data could not be fetched. Base comparison on road metadata, terrain, and weather only.")

    for i, rd in enumerate(routes):
        color = ROUTE_COLOR_NAMES[i % len(ROUTE_COLOR_NAMES)]
        segs = rd.segments
        busy = sum(1 for s in segs if sum(s.poi_density.values()) >= 4)
        green = sum(1 for s in segs if s.greenery_score > 0)
        empty = sum(1 for s in segs if not s.pois)
        road_types = sorted({s.road_type for s in segs if s.road_type != "unknown"})
        strategy_desc = STRATEGY_DESCRIPTIONS.get(rd.strategy, rd.strategy)

        lines.append(f"\n{color.capitalize()} route ({strategy_desc}): {rd.distance_km:.1f} km, {rd.duration_min:.0f} min, "
                      f"{len(segs)} segments - {busy} busy, {green} green, {empty} empty.")
        if road_types:
            lines.append(f"  Road types: {', '.join(road_types)}")

        es = rd.elevation_summary
        if es.total_ascent_m or es.total_descent_m:
            lines.append(f"  Terrain: {es.total_ascent_m:.0f}m ascent, {es.total_descent_m:.0f}m descent"
                          f"{', steep in places' if es.steep_segment_orders else ''}.")

        rain_points = [p for p in rd.enrichment_points if p.weather and "rain" in p.weather.condition.lower()]
        if rain_points:
            lines.append(f"  Weather along route: rain expected near segment {rain_points[0].segment_order}.")

        pois_named = []
        for seg in segs:
            for poi in seg.pois:
                for label, (category, kinds) in POI_DENSITY_LABELS.items():
                    if poi.category == category and (kinds is None or poi.kind in kinds):
                        pois_named.append(f"{poi.name} ({label})")
                        break
        if pois_named:
            lines.append(f"  Notable places: {', '.join(dict.fromkeys(pois_named))[:300]}")

    lines.append("\nCompare the routes and recommend one, mentioning specific place names as evidence.")
    return "\n".join(lines)


def narrate_comparison(origin: PlaceInfo, destination: PlaceInfo, routes: list[RouteData], query: str, poi_ok: bool, intent: str = "fastest") -> str:
    prompt = _build_comparison_prompt(origin, destination, routes, query, poi_ok, intent)
    return call_groq_chat(
        messages=[{"role": "system", "content": COMPARE_SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
        model=GROQ_ANALYSIS_MODEL, timeout=180, json_mode=False, temperature=0.7,
    )
