# SYSTEM.md — RouteMind (Rahnuma)

Technical/architectural reference. For a plain-English tour of *what this does*, see the README.

---

## 1. Repository layout

```
routeMind/
├── backend/
│   ├── main.py                        FastAPI entrypoint
│   ├── config.py                       every constant lives here — URLs, thresholds, magic numbers
│   ├── models.py                        Pydantic schemas — shared request/response contract
│   ├── routers/
│   │   ├── route_planner.py               POST /plan, /plan/stream — thin; no logic of its own
│   │   ├── explore.py                      POST /explore — Tool 2 entrypoint
│   │   └── orchestrator.py                  POST /orchestrator/classify, /orchestrator/general
│   └── services/                         one file per concern, independently testable
│       ├── geocoding.py                    Nominatim (place name -> coordinates)
│       ├── weather.py                       Open-Meteo current conditions
│       ├── elevation.py                      Open-Meteo elevation
│       ├── routing.py                         OSRM route requests
│       ├── segmentation.py                     splits a route into segments + road metadata
│       ├── pois.py                               Overpass POIs; greenery/density scoring
│       ├── enrichment.py                          weather + elevation sampled every N segments
│       ├── narrative.py                            Groq: query parsing + route narrative writing
│       ├── intent.py                                 Tier 2: classifies fastest/scenic/avoid_* intent
│       ├── scenic.py                                  Tier 2: quiet/green waypoint search
│       ├── route_strategy.py                          Tier 1 & 2: guarantees >=N routes, applies intent
│       ├── query_router.py                              orchestrator's route/explore/general classifier
│       ├── place_explorer.py                              Tool 2 pipeline
│       ├── web_search.py                                    Tavily-backed current web context
│       └── geo_utils.py                                       shared haversine/sampling helpers
└── frontend/
    ├── app.py                            entrypoint: chat, map, results, orchestrator dispatch
    ├── api_client.py                       the ONLY module that calls the backend
    ├── map_view.py                          builds the Folium map (route + explore layers)
    ├── components.py                         route cards, segment details, place card
    └── styles.py                               CSS
```

**Reading order:** `config.py` (every tunable number lives there) → `routers/route_planner.py` → `services/route_strategy.py` → `services/intent.py`. That covers the core route-planning path; `routers/explore.py` → `services/place_explorer.py` covers Tool 2 separately.

**Run-location constraint:** both apps use plain top-level imports (`from config import ...`, `from services import ...`), so each must be run with its own folder (`backend/`, `frontend/`) as the current working directory — not from the project root.

---

## 2. Request flow — route planning

```
User message
    │
    ▼
POST /orchestrator/classify   (services/query_router.py)
    │   LLM classifies into: "route" | "explore" | "general"
    │   (regex fallback fires only if the LLM call fails entirely)
    ▼
"route" → POST /plan/stream   (routers/route_planner.py — thin, delegates everything)
    │
    ▼
services/route_strategy.py :: gather_routes(origin, destination, intent)
    1. Base OSRM call with alternatives=True                    → tag "default"
    2. Tier 2 (intent-driven):
         intent == "scenic"        → scenic.find_quiet_waypoint() → route through it → tag "scenic_waypoint"
         intent in INTENT_EXCLUDE_MAP → OSRM call with `exclude=...`  → tag <intent name>
    3. Dedupe (services/routing.py::routes_are_duplicates, tolerance=0.02)
    4. Tier 1 (fallback): if still < MIN_ROUTES_GUARANTEED, force one more
       OSRM call excluding motorways                             → tag "fallback_no_motorway"
    5. Return top 3 distinct routes (capped — the UI/map is built for up to 3 colors)
    │
    ▼
services/segmentation.py → split each route into segments + road-class metadata
services/enrichment.py    → sample weather + elevation every ENRICHMENT_EVERY_N_SEGMENTS (5) segments
services/pois.py           → Overpass POIs along the route, greenery/density scoring
services/narrative.py       → Groq writes the plain-English comparison/explanation
    │
    ▼
Streamed progress + final result → frontend renders map (map_view.py) + route cards (components.py)
```

---

## 3. Request flow — Place Explorer (Tool 2)

```
"explore" → POST /explore (routers/explore.py)
    ▼
services/place_explorer.py
    1. geocoding.py       → resolve place name to coordinates
    2. Nominatim           → boundary polygon (not just a point)
    3. pois.py              → nearby POIs via Overpass
    4. web_search.py         → Tavily: CURRENT web context (not a static encyclopedia summary)
    5. narrative.py           → LLM synthesizes a description grounded in all of the above
    ▼
Frontend renders: boundary polygon on map, color-coded POI markers, place card
    (quick facts, sources, nearby-places list)
```

---

## 4. Two-tier route-shaping system (the core design)

This is the load-bearing idea of the whole backend, and it's explicitly named in code comments as "Tier 1" and "Tier 2":

- **Tier 1 — guarantee real alternatives.** OSRM's `alternatives=true` is best-effort and frequently returns just one route. `route_strategy.py` treats "give the user something to compare" as a hard requirement: if fewer than `MIN_ROUTES_GUARANTEED` distinct routes exist after everything else, it forces one more OSRM request with `exclude="motorway"` (`FALLBACK_EXCLUDE`), guaranteeing a genuinely different path rather than near-duplicates. **Note:** the constant in `config.py` currently sets `MIN_ROUTES_GUARANTEED = 3` — some prose documentation elsewhere describes this as "at least 2"; the code is the source of truth.
- **Tier 2 — make routing "understand" semantic intent.** Neither OSRM nor typical routing APIs support a "scenic" or "peaceful" parameter — only boolean modifiers like avoid-toll/highway/ferry. `services/intent.py` has the LLM classify a request into one of `INTENT_LABELS = ["fastest", "scenic", "avoid_highways", "avoid_traffic_signals"]` using natural-language understanding, not keyword matching (so "I'm not in a rush, just want a nice drive" correctly maps to `scenic`, with no literal keyword match). `route_strategy.py` then turns that label into an actual routing decision — `avoid_highways` maps to OSRM's `exclude` parameter (`INTENT_EXCLUDE_MAP`); `scenic` triggers `scenic.py::find_quiet_waypoint()` to find a real nearby park/garden/water body via Overpass and route through it as a waypoint.

Every route returned carries a `"strategy"` field (`default`, `scenic_waypoint`, `avoid_highways`, `fallback_no_motorway`, etc.) so the frontend can badge it and the narrative agent can explain *why* it exists, rather than presenting unlabeled alternatives.

---

## 5. Two different Groq models for two different jobs

`config.py` explicitly defines separate models for separate tasks:

```python
GROQ_PARSE_MODEL = "openai/gpt-oss-20b"       # small/fast — extraction & classification
GROQ_ANALYSIS_MODEL = "openai/gpt-oss-120b"   # larger — route comparison narrative
```

The smaller/faster model handles latency-sensitive, structurally simple jobs (origin/destination extraction, intent classification, route/explore/general classification); the larger model is reserved for the actual narrative writing, where quality of prose matters more than speed. This is a deliberate cost/latency-vs-quality split, not an oversight — any change to "which model does what" should preserve this separation rather than defaulting everything to one model.

---

## 6. Resilience patterns worth knowing about

- **LLM classification always has a non-LLM fallback.** `query_router.py::classify_category()` tries the Groq call first, but if it throws for any reason, falls back to a plain regex match (`_ROUTE_PATTERN`, `_EXPLORE_PATTERN`) before defaulting to `"general"`. A Groq outage degrades routing-quality-of-classification, but never takes the app down entirely.
- **Route gathering degrades gracefully at every stage.** In `route_strategy.py::gather_routes()`, both the Tier 2 intent-driven call and the Tier 1 fallback call are wrapped in `try/except: pass` — if either OSRM request fails, the function proceeds with whatever routes it already has rather than raising. Worst case (even the fallback call fails), the code comment is explicit: "a single route is still usable."
- **Deduplication uses a distance tolerance, not exact matching** (`ROUTE_DEDUPE_TOLERANCE = 0.02` in `routing.py::routes_are_duplicates()`), since two routing requests can produce coordinate sequences that are essentially the same physical road but not byte-identical.

---

## 7. Key architectural/design decisions

| Decision | Why |
|---|---|
| Frontend never calls OSRM/Overpass/Groq/Tavily directly | Every external call funnels through the backend's own endpoints (`api_client.py` is the frontend's *only* HTTP module). Keeps the UI simple and lets the backend be reused by a different client later without duplicating routing logic. |
| Intent classified by an LLM, not keyword rules | Free map APIs only expose boolean avoid-toll/highway/ferry flags — nothing semantic. An LLM can correctly map varied natural phrasing ("I'm not in a rush, just want a nice drive") to the right intent label without a brittle keyword list. |
| Weather + elevation sampled periodically along the route, not just at endpoints | Checking only origin/destination weather misses conditions partway through a long route (`ENRICHMENT_EVERY_N_SEGMENTS = 5`) — this is explicitly called out in code/README as new behavior vs. an earlier, simpler version of the app. |
| Place Explorer uses live web search instead of a static summary | A static encyclopedia-style description never changes; Tavily search surfaces current news/events near a place, which is the actual differentiator of the "explore" mode. |
| Modular `services/` split, one concern per file | Replaces an earlier ~1000-line monolithic script (noted in the project's own README); each service is independently testable and has one clear responsibility. |

---

## 8. Known shortcomings

- **All external mapping/weather/POI services are free, third-party, and unauthenticated** (Nominatim, OSRM's public router, Overpass, Open-Meteo) — none of these guarantee uptime or rate-limit headroom for production traffic; there's no visible retry/backoff or self-hosted fallback for any of them beyond the route-gathering `try/except` patterns in §6.
- **`MIN_ROUTES_GUARANTEED` documentation drift** — the constant is `3` in `config.py`, but prose elsewhere describes the guarantee as "at least 2." Worth reconciling before relying on either number in downstream documentation or UI copy.
- **No conversation/session persistence** — like the other Streamlit-frontend projects in this collection, conversation state lives only in the browser session; a refresh loses it.
- **Capped at 3 routes returned**, regardless of how many distinct strategies could theoretically apply — a hard `[:3]` slice in `route_strategy.py`, tied to the UI being "built for up to 3 colors." Adding a 4th meaningful strategy (e.g. avoid_traffic_signals *and* scenic simultaneously) would currently just get dropped rather than surfaced.
- **No caching layer** visible for geocoding, routing, or POI results — every request re-hits Nominatim/OSRM/Overpass fresh, even for a repeated or near-identical query, which is both slower and heavier on shared free public infrastructure than necessary.
- **Intent classification and route/explore/general classification both depend on the LLM parse model being available** — while there's a regex fallback for route/explore/general classification, `services/intent.py`'s fastest/scenic/avoid_* classification doesn't appear to have an equivalent non-LLM fallback documented, so a Groq outage there would need to be handled by whatever calls it (likely defaulting silently or erroring, depending on `narrative.py::call_groq_chat`'s own error behavior).
- **No authentication or rate limiting** on any backend endpoint — `/plan`, `/plan/stream`, `/explore`, and the orchestrator endpoints are all open, so anyone reaching the backend can spend Groq/Tavily quota freely.
