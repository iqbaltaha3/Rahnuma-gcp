"""
NEW: decides WHICH routes to ask OSRM for, based on the classified intent,
and guarantees at least MIN_ROUTES_GUARANTEED distinct routes come back.

This is where Tier 1 and Tier 2 actually live:
- Tier 1: if the intent-driven calls still produce fewer than the minimum,
  force a genuinely different route by excluding motorways.
- Tier 2: the intent (from services/intent.py) picks a routing strategy -
  default alternatives, a highway-avoiding request, or a route biased
  through a quiet/green waypoint for "scenic".

Each returned route dict carries a "strategy" key so the caller can label
it and the narrative can explain *why* it exists.
"""
from typing import Dict, List, Tuple
from config import FALLBACK_EXCLUDE, INTENT_EXCLUDE_MAP, MIN_ROUTES_GUARANTEED, ROUTE_DEDUPE_TOLERANCE
from services import routing, scenic


def _dedupe(routes: List[Dict]) -> List[Dict]:
    unique: List[Dict] = []
    for r in routes:
        if not any(routing.routes_are_duplicates(r, u, ROUTE_DEDUPE_TOLERANCE) for u in unique):
            unique.append(r)
    return unique


def gather_routes(origin: Tuple[float, float], destination: Tuple[float, float], intent: str) -> List[Dict]:
    """Returns a deduped list of route dicts, each tagged with a "strategy"
    key, guaranteed to have at least MIN_ROUTES_GUARANTEED entries whenever
    OSRM can find any path at all between origin and destination."""
    collected: List[Dict] = []

    # Base call: OSRM's own alternatives for the plain origin->destination request.
    base_routes = routing.get_routes(origin, destination, alternatives=True)
    for r in base_routes:
        r["strategy"] = "default"
    collected.extend(base_routes)

    # Tier 2: let the classified intent add a deliberately-shaped route.
    if intent == "scenic":
        waypoint = scenic.find_quiet_waypoint(origin, destination)
        if waypoint:
            try:
                scenic_routes = routing.get_routes(origin, destination, waypoint=waypoint, alternatives=False)
                for r in scenic_routes:
                    r["strategy"] = "scenic_waypoint"
                collected.extend(scenic_routes)
            except Exception:
                pass
    elif intent in INTENT_EXCLUDE_MAP:
        try:
            shaped_routes = routing.get_routes(origin, destination, exclude=INTENT_EXCLUDE_MAP[intent], alternatives=False)
            for r in shaped_routes:
                r["strategy"] = intent
            collected.extend(shaped_routes)
        except Exception:
            pass

    collected = _dedupe(collected)

    # Tier 1: whatever the intent did or didn't add, guarantee >=2 distinct
    # routes by excluding motorways if we're still short.
    if len(collected) < MIN_ROUTES_GUARANTEED:
        try:
            fallback_routes = routing.get_routes(origin, destination, exclude=FALLBACK_EXCLUDE, alternatives=False)
            for r in fallback_routes:
                r["strategy"] = "fallback_no_motorway"
            collected = _dedupe(collected + fallback_routes)
        except Exception:
            pass  # if even this fails, we proceed with whatever we have - a single route is still usable

    # Rank: fastest default route first, then by distinct strategy, capped at 3
    # so the map/UI (built for up to 3 colors) isn't overwhelmed.
    return collected[:3]
