"""
NEW: previously the app only knew weather at the origin and destination, and
had no concept of terrain at all. This service samples weather AND elevation
every N segments along the route (config: ENRICHMENT_EVERY_N_SEGMENTS),
then derives a simple elevation summary (ascent/descent/steep stretches)
that both the UI and the LLM narrative can use.
"""
from typing import List
from config import ENRICHMENT_EVERY_N_SEGMENTS, STEEP_GRADE_PERCENT_THRESHOLD
from models import ElevationSummary, EnrichmentPoint, Segment
from services import elevation as elevation_service
from services import weather as weather_service
from services.geo_utils import haversine_km


def pick_enrichment_segments(segments: List[Segment], every_n: int = ENRICHMENT_EVERY_N_SEGMENTS) -> List[Segment]:
    """Always includes the first and last segment, plus every Nth in between."""
    if not segments:
        return []
    picked = [seg for seg in segments if seg.order == 1 or seg.order % every_n == 0]
    if segments[-1] not in picked:
        picked.append(segments[-1])
    return picked


def build_enrichment_points(segments: List[Segment]) -> List[EnrichmentPoint]:
    """Fetches elevation (batched) and weather (per-point) for the chosen segments."""
    chosen = pick_enrichment_segments(segments)
    if not chosen:
        return []

    midpoints = [seg.points[len(seg.points) // 2] for seg in chosen]
    elevations = elevation_service.fetch_elevations(midpoints)

    points = []
    for seg, (lat, lon), elev in zip(chosen, midpoints, elevations):
        try:
            w = weather_service.fetch_weather(lat, lon)
        except Exception:
            w = None
        points.append(EnrichmentPoint(segment_order=seg.order, lat=lat, lon=lon, elevation_m=elev, weather=w))
    return points


def summarize_elevation(points: List[EnrichmentPoint]) -> ElevationSummary:
    """Derives total ascent/descent and flags steep stretches between
    consecutive enrichment points (grade = rise / run)."""
    elevations = [p.elevation_m for p in points if p.elevation_m is not None]
    if not elevations:
        return ElevationSummary()

    summary = ElevationSummary(min_elevation_m=min(elevations), max_elevation_m=max(elevations))

    for prev, curr in zip(points, points[1:]):
        if prev.elevation_m is None or curr.elevation_m is None:
            continue
        rise_m = curr.elevation_m - prev.elevation_m
        if rise_m > 0:
            summary.total_ascent_m += rise_m
        else:
            summary.total_descent_m += -rise_m

        run_km = haversine_km((prev.lat, prev.lon), (curr.lat, curr.lon))
        if run_km > 0:
            grade_pct = abs(rise_m) / (run_km * 1000) * 100
            if grade_pct >= STEEP_GRADE_PERCENT_THRESHOLD:
                summary.steep_segment_orders.append(curr.segment_order)

    summary.total_ascent_m = round(summary.total_ascent_m, 1)
    summary.total_descent_m = round(summary.total_descent_m, 1)
    return summary
