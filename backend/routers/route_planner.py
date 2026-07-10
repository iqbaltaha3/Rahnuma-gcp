"""
The one and only orchestration point. This router just calls services in
order and assembles the response - it doesn't know HOW geocoding, POIs,
elevation, or routing strategy work, only WHEN to call them. Keep it that
way: if you're adding logic here beyond sequencing and error handling, it
probably belongs in a service module instead.
"""
import json
import asyncio
import concurrent.futures
from typing import Callable, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from config import POI_MAX_SAMPLES, POI_SAMPLE_SPACING_KM
from models import PlanRequest, PlanResponse, RouteData
from services import enrichment, geocoding, intent as intent_service, narrative, pois, route_strategy, segmentation, weather
from services.geo_utils import sample_polyline, haversine_km

router = APIRouter()


# ---------- Original synchronous endpoint (unchanged) ----------
@router.post("/plan", response_model=PlanResponse)
def plan_route(request: PlanRequest) -> PlanResponse:
    # (unchanged – keep the original as-is for backward compatibility)
    try:
        origin_text, destination_text = narrative.parse_query(request.query)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

    route_intent = intent_service.classify_intent(request.query)

    try:
        origin = geocoding.geocode(origin_text)
        destination = geocoding.geocode(destination_text)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

    for place in (origin, destination):
        try:
            place.weather = weather.fetch_weather(place.lat, place.lon)
        except Exception:
            pass

    try:
        raw_routes = route_strategy.gather_routes((origin.lat, origin.lon), (destination.lat, destination.lon), route_intent)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

    # ---- NEW ORDER: segment first, then sample from segments ----
    # First, build segments for all routes (without POIs yet)
    routes_data = []
    for idx, r in enumerate(raw_routes):
        seg_len = segmentation.compute_segment_length(r["distance_km"])
        segments = segmentation.segment_route(r["polyline"], r["steps"], seg_len)
        routes_data.append({
            "index": idx,
            "distance_km": r["distance_km"],
            "duration_min": r["duration_min"],
            "polyline": r["polyline"],
            "steps": r["steps"],
            "segments": segments,
            "strategy": r.get("strategy", "default"),
        })

    # Collect sample points from segments (midpoints of each segment)
    all_samples = []
    seen = set()
    for rd in routes_data:
        for seg in rd["segments"]:
            mid_idx = len(seg.points) // 2
            lat, lon = seg.points[mid_idx]
            key = (round(lat, 4), round(lon, 4))
            if key not in seen:
                seen.add(key)
                all_samples.append((lat, lon))

    poi_ok = True
    try:
        all_pois = pois.fetch_pois_from_samples(all_samples)
    except Exception:
        all_pois, poi_ok = [], False

    # Assign POIs to segments
    for rd in routes_data:
        if all_pois:
            pois.assign_pois_to_segments(rd["segments"], all_pois)
        pois.compute_greenery_and_density(rd["segments"])

    # Now build the final RouteData objects with enrichment
    final_routes_data = []
    for idx, rd in enumerate(routes_data):
        try:
            enrichment_points = enrichment.build_enrichment_points(rd["segments"])
        except Exception:
            enrichment_points = []
        elevation_summary = enrichment.summarize_elevation(enrichment_points)
        final_routes_data.append(RouteData(
            index=idx,
            distance_km=rd["distance_km"],
            duration_min=rd["duration_min"],
            polyline=rd["polyline"],
            segments=rd["segments"],
            enrichment_points=enrichment_points,
            elevation_summary=elevation_summary,
            strategy=rd["strategy"],
        ))

    try:
        narrative_text = narrative.narrate_comparison(origin, destination, final_routes_data, request.query, poi_ok, route_intent)
    except Exception as e:
        narrative_text = f"(Could not generate AI narrative: {e})"

    return PlanResponse(
        origin=origin,
        destination=destination,
        routes=final_routes_data,
        all_pois=all_pois,
        narrative=narrative_text,
        poi_fetch_succeeded=poi_ok,
        intent=route_intent,
    )


# ---------- Progress‑aware version (with reordered steps) ----------
def plan_route_with_progress(
    request: PlanRequest,
    progress_callback: Optional[Callable[[str], None]] = None
) -> PlanResponse:
    """
    Same as plan_route, but calls progress_callback(message) at each major step.
    Raises HTTPException on failure.
    """
    if progress_callback:
        progress_callback("Parsing your query...")
    try:
        origin_text, destination_text = narrative.parse_query(request.query)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

    if progress_callback:
        progress_callback("Classifying route intent...")
    route_intent = intent_service.classify_intent(request.query)

    if progress_callback:
        progress_callback(f"Geocoding '{origin_text}'...")
    try:
        origin = geocoding.geocode(origin_text)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Failed to geocode origin: {e}")

    if progress_callback:
        progress_callback(f"Geocoding '{destination_text}'...")
    try:
        destination = geocoding.geocode(destination_text)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Failed to geocode destination: {e}")

    if progress_callback:
        progress_callback("Fetching weather at origin and destination...")
    for place in (origin, destination):
        try:
            place.weather = weather.fetch_weather(place.lat, place.lon)
        except Exception:
            pass

    if progress_callback:
        progress_callback("Finding route alternatives...")
    try:
        raw_routes = route_strategy.gather_routes(
            (origin.lat, origin.lon),
            (destination.lat, destination.lon),
            route_intent
        )
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Routing failed: {e}")

    # ---- REORDERED: build segments first ----
    if progress_callback:
        progress_callback("Building route segments...")
    routes_data = []
    for idx, r in enumerate(raw_routes):
        seg_len = segmentation.compute_segment_length(r["distance_km"])
        segments = segmentation.segment_route(r["polyline"], r["steps"], seg_len)
        routes_data.append({
            "index": idx,
            "distance_km": r["distance_km"],
            "duration_min": r["duration_min"],
            "polyline": r["polyline"],
            "steps": r["steps"],
            "segments": segments,
            "strategy": r.get("strategy", "default"),
        })

    # Sample points from segments (midpoints)
    if progress_callback:
        progress_callback("Sampling points from segments for Points of Interest...")
    all_samples = []
    seen = set()
    for rd in routes_data:
        for seg in rd["segments"]:
            mid_idx = len(seg.points) // 2
            lat, lon = seg.points[mid_idx]
            key = (round(lat, 4), round(lon, 4))
            if key not in seen:
                seen.add(key)
                all_samples.append((lat, lon))

    poi_ok = True
    if progress_callback:
        progress_callback("Fetching Points of Interest (may take a moment)...")
    try:
        all_pois = pois.fetch_pois_from_samples(all_samples)
    except Exception:
        all_pois, poi_ok = [], False

    if progress_callback:
        progress_callback("Assigning POIs to segments...")
    for rd in routes_data:
        if all_pois:
            pois.assign_pois_to_segments(rd["segments"], all_pois)
        pois.compute_greenery_and_density(rd["segments"])

    if progress_callback:
        progress_callback("Enriching segments with elevation and weather...")
    final_routes_data = []
    for idx, rd in enumerate(routes_data):
        try:
            enrichment_points = enrichment.build_enrichment_points(rd["segments"])
        except Exception:
            enrichment_points = []
        elevation_summary = enrichment.summarize_elevation(enrichment_points)
        final_routes_data.append(RouteData(
            index=idx,
            distance_km=rd["distance_km"],
            duration_min=rd["duration_min"],
            polyline=rd["polyline"],
            segments=rd["segments"],
            enrichment_points=enrichment_points,
            elevation_summary=elevation_summary,
            strategy=rd["strategy"],
        ))

    if progress_callback:
        progress_callback("Generating AI narrative...")
    try:
        narrative_text = narrative.narrate_comparison(
            origin, destination, final_routes_data,
            request.query, poi_ok, route_intent
        )
    except Exception as e:
        narrative_text = f"(Could not generate AI narrative: {e})"

    if progress_callback:
        progress_callback("Done!")

    return PlanResponse(
        origin=origin,
        destination=destination,
        routes=final_routes_data,
        all_pois=all_pois,
        narrative=narrative_text,
        poi_fetch_succeeded=poi_ok,
        intent=route_intent,
    )


# ---------- Streaming endpoint (unchanged) ----------
@router.get("/plan/stream")
async def plan_route_stream(query: str):
    request = PlanRequest(query=query)

    async def event_generator():
        queue = asyncio.Queue()

        def progress_callback(msg: str):
            queue.put_nowait(msg)

        def run_plan():
            try:
                result = plan_route_with_progress(request, progress_callback)
                return ("success", result)
            except HTTPException as e:
                return ("error", e.detail)
            except Exception as e:
                return ("error", str(e))

        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(run_plan)
            while not future.done() or not queue.empty():
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=0.1)
                    yield f"data: {json.dumps({'type': 'progress', 'message': msg})}\n\n"
                except asyncio.TimeoutError:
                    continue
            status, data = future.result()
            if status == "success":
                yield f"data: {json.dumps({'type': 'result', 'data': data.dict()})}\n\n"
            else:
                yield f"data: {json.dumps({'type': 'error', 'message': data})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")