# 🗺️ RouteMind / Rahnuma – Conversational Route Planner

A conversational route planner that turns natural language queries into detailed
route comparisons — segmented, enriched with POIs, terrain, and weather along
the way, and explained in plain English.

## Architecture

```
backend/            FastAPI service — all route-planning logic
├── main.py           app entrypoint
├── config.py          every constant lives here
├── models.py           Pydantic schemas (shared request/response contract)
├── routers/
│   ├── route_planner.py   POST /plan, /plan/stream — route pipeline, no logic of its own
│   ├── explore.py           POST /explore — Tool 2: Place Explorer
│   └── orchestrator.py       POST /orchestrator/classify, /orchestrator/general — NEW
└── services/          one file per concern, each independently testable
    ├── geocoding.py       Nominatim
    ├── weather.py          Open-Meteo current conditions
    ├── elevation.py        Open-Meteo elevation
    ├── routing.py           OSRM
    ├── segmentation.py       splits route into segments + road metadata
    ├── pois.py                 Overpass POIs, greenery/density scoring
    ├── enrichment.py            weather + elevation every N segments
    ├── narrative.py              Groq LLM: query parsing + route narrative
    ├── intent.py                  Tier 2: fastest/scenic/avoid_highways/... classification
    ├── scenic.py                   Tier 2: quiet/green waypoint search
    ├── route_strategy.py            Tier 1 & 2: guarantees >=2 routes, applies intent
    ├── query_router.py               NEW: orchestrator's route/explore/general classifier
    ├── place_explorer.py              NEW: Tool 2 pipeline
    ├── web_search.py                   NEW: Tavily-backed current web context
    └── geo_utils.py                     shared haversine/sampling helpers

frontend/            Streamlit UI — talks to the backend over HTTP, no route logic
├── app.py              entrypoint: chat, map, results, orchestrator dispatch
├── api_client.py         the only module that calls the backend
├── map_view.py             builds the Folium map (route + explore layers)
├── components.py            route cards, segment details, place card
└── styles.py                  CSS
```

The frontend never calls OSRM/Overpass/Groq/Tavily directly — only the
backend's endpoints. This keeps the UI simple and lets the backend be reused
by any other client later (a mobile app, a CLI, etc).

## What's new vs the original single-file app

- **Elevation**: previously not tracked at all. Now every route has a terrain
  profile (total ascent/descent, steep stretches) via `services/elevation.py`.
- **Weather along the route**: previously only fetched at origin/destination.
  Now sampled every `ENRICHMENT_EVERY_N_SEGMENTS` segments (default 5, see
  `backend/config.py`) via `services/enrichment.py`, so the narrative and map
  can flag e.g. "rain expected near segment 20" or a steep climb.
- **Modular structure**: FastAPI backend + Streamlit frontend, replacing the
  ~1000-line monolithic scripts.
- **Guaranteed route comparison (Tier 1)**: OSRM's `alternatives=true` is
  best-effort - it often returns just one route. `services/route_strategy.py`
  now guarantees at least `MIN_ROUTES_GUARANTEED` (2) distinct routes by
  requesting a motorway-excluded alternative whenever OSRM would otherwise
  give back only one.
- **Intent-aware routing (Tier 2)**: neither Google's Routes API nor OSRM
  have a "scenic"/"peaceful" parameter - both only support boolean
  avoid-toll/highway/ferry modifiers, nothing semantic. So `services/intent.py`
  has the LLM classify the request naturally (no keyword matching) into one
  of `fastest / scenic / avoid_highways / avoid_traffic_signals`, and
  `services/route_strategy.py` turns that into an actual routing decision:
  `avoid_highways` maps to OSRM's `exclude` parameter; `scenic` uses
  `services/scenic.py` to find a nearby park/garden/water body via Overpass
  and routes through it as a waypoint. Every route is tagged with the
  `strategy` that produced it, shown as a badge in the UI and explained by
  name in the AI narrative.
- **Orchestrator (NEW)**: `services/query_router.py` + `routers/orchestrator.py`
  classify each query as `route` / `explore` / `general` (LLM-based, regex
  fallback). The frontend calls `/orchestrator/classify` first, then
  dispatches to the matching tool endpoint - `/plan/stream` (unchanged, keeps
  its live progress bar), `/explore` (new), or `/orchestrator/general` (a
  plain LLM reply for anything else).
- **Place Explorer (NEW - Tool 2)**: `services/place_explorer.py` + `routers/explore.py`.
  Given a place name, geocodes it, pulls a boundary polygon from Nominatim,
  fetches nearby POIs via Overpass, gets **current** web context via Tavily
  search (not a static Wikipedia summary - this surfaces recent news/events,
  not just encyclopedic history), and has the LLM synthesize a description
  grounded in all of it. The map renders the boundary as a filled polygon
  with color-coded POI markers; the UI shows a place card with quick facts,
  sources, and a nearby-places list.

## Running it locally

Run each app from **inside its own folder** — imports are written as plain
top-level names (`from config import ...`, `from services import ...`) that
resolve correctly once that folder is your current directory. Don't run
these from the project root.

**1. Backend**
```bash....
cd backend
pip install -r requirements.txt
export GROQ_API_KEY=*****
export TAVILY_API_KEY=**********
uvicorn main:app --reload --port 8000
```

**2. Frontend** (separate terminal)
```bash
cd frontend
pip install -r requirements.txt
export ROUTEMIND_BACKEND_URL=http://localhost:8000  
streamlit run app.py
```

## Deploying the backend to Cloud Run (Cloud Build CI/CD)

`backend/Dockerfile` and `cloudbuild.yaml` (project root) set up a
push-to-deploy pipeline:

1. One-time setup (see comments at the top of `cloudbuild.yaml` for exact
   commands): create an Artifact Registry repo, store `GROQ_API_KEY` and
   `TAVILY_API_KEY` in Secret Manager, and grant Cloud Build's service
   account permission to deploy to Cloud Run and read both secrets.
2. In the Cloud Console, create a Cloud Build trigger on this repo (push to
   `main`) pointing at `cloudbuild.yaml`.
3. Every push builds the backend image, pushes it to Artifact Registry, and
   deploys it to Cloud Run.
4. Point the Streamlit frontend at the deployed URL:
   `export ROUTEMIND_BACKEND_URL=https://<your-cloud-run-url>`.

The Dockerfile only copies `backend/` and binds to Cloud Run's `$PORT` — the
frontend isn't part of this image and should be deployed/run separately
(e.g. Streamlit Community Cloud, or your own host).

Open the Streamlit URL it prints, and ask something like:
> "How do I get from Okhla to Gurugram? I want a peaceful journey."

## Data Sources

All free, except Groq (query parsing + narrative) and Tavily (Place Explorer's
current web context), both of which need an API key:

- **Geocoding & boundaries**: [Nominatim](https://nominatim.openstreetmap.org)
- **Routing**: [OSRM](http://project-osrm.org)
- **POIs**: [Overpass API](https://overpass-api.de)
- **Weather & Elevation**: [Open-Meteo](https://open-meteo.com)
- **Narrative & classification**: [Groq](https://groq.com)
- **Current place context**: [Tavily](https://tavily.com)

## License

MIT.
