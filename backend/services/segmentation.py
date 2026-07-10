"""Splits a route into roughly-equal segments and attaches road metadata
(names, road type, speed, turns) to each one from OSRM's step data."""
from typing import Dict, List, Tuple
from config import (
    MAX_SEGMENT_KM, MIN_SEGMENT_KM, ROAD_CLASS_MAP, TARGET_SEGMENTS, TURN_TYPES,
)
from models import Segment
from services.geo_utils import distance_from_start, haversine_km


def compute_segment_length(total_distance_km: float) -> float:
    if total_distance_km <= 0:
        return MIN_SEGMENT_KM
    length = total_distance_km / TARGET_SEGMENTS
    return max(MIN_SEGMENT_KM, min(length, MAX_SEGMENT_KM))


def segment_route(polyline: List[Tuple[float, float]], steps: List[Dict], segment_length_km: float) -> List[Segment]:
    if len(polyline) < 2:
        raise ValueError("Route polyline too short to segment.")

    segments: List[Segment] = []
    current_points = [polyline[0]]
    current_dist = 0.0
    seg_order = 1

    def _new_segment(order, points, dist):
        return Segment(
            order=order, points=points, start=points[0], end=points[-1],
            distance_km=round(dist, 3),
        )

    for i in range(1, len(polyline)):
        step_dist = haversine_km(polyline[i - 1], polyline[i])
        current_dist += step_dist
        current_points.append(polyline[i])
        if current_dist >= segment_length_km:
            segments.append(_new_segment(seg_order, current_points, current_dist))
            seg_order += 1
            current_points = [polyline[i]]
            current_dist = 0.0
    if len(current_points) > 1:
        segments.append(_new_segment(seg_order, current_points, current_dist))

    _attach_road_metadata(segments, steps, polyline)
    for seg in segments:
        if seg.duration_sec > 0:
            seg.avg_speed_kmh = round(seg.distance_km / (seg.duration_sec / 3600), 1)

    return segments


def _attach_road_metadata(segments: List[Segment], steps: List[Dict], polyline: List[Tuple[float, float]]) -> None:
    start_dists = [distance_from_start(seg.start, polyline) for seg in segments]
    end_dists = [distance_from_start(seg.end, polyline) for seg in segments]

    for step in steps:
        if not step["geometry"]:
            continue
        mid_lat, mid_lon = step["geometry"][len(step["geometry"]) // 2]
        mid_dist = distance_from_start((mid_lat, mid_lon), polyline)
        for i, seg in enumerate(segments):
            if not (start_dists[i] <= mid_dist <= end_dists[i]):
                continue
            if step["name"] and step["name"] not in seg.road_names:
                seg.road_names.append(step["name"])
            if step.get("maneuver_type") and step["maneuver_type"] not in seg.highway_types:
                seg.highway_types.append(step["maneuver_type"])
            if seg.road_type == "unknown":
                for cls in step["classes"]:
                    if cls in ROAD_CLASS_MAP:
                        seg.road_type = ROAD_CLASS_MAP[cls]
                        break
            if step["speed"] is not None and (seg.speed_limit is None or step["speed"] > seg.speed_limit):
                seg.speed_limit = step["speed"]
            if step["maneuver_type"] in TURN_TYPES:
                seg.turn_count += 1
            seg.duration_sec += step["duration"]
            break
