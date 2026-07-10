"""Small geometry helpers shared by segmentation, POIs, and enrichment."""
import math
from typing import List, Tuple


def haversine_km(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    lat1, lon1 = a
    lat2, lon2 = b
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def distance_from_start(point: Tuple[float, float], polyline: List[Tuple[float, float]]) -> float:
    """Cumulative distance along polyline up to the given point."""
    d = 0.0
    for i in range(1, len(polyline)):
        d += haversine_km(polyline[i - 1], polyline[i])
        if abs(polyline[i][0] - point[0]) < 1e-6 and abs(polyline[i][1] - point[1]) < 1e-6:
            return d
    return d


def sample_polyline(polyline: List[Tuple[float, float]], spacing_km: float, max_samples: int) -> List[Tuple[float, float]]:
    """Evenly-spaced points along a polyline, always including the first and last."""
    if not polyline:
        return []
    total_km = sum(haversine_km(polyline[i - 1], polyline[i]) for i in range(1, len(polyline)))
    if total_km / spacing_km > max_samples:
        spacing_km = total_km / max_samples

    samples = [polyline[0]]
    acc = 0.0
    for i in range(1, len(polyline)):
        acc += haversine_km(polyline[i - 1], polyline[i])
        if acc >= spacing_km:
            samples.append(polyline[i])
            acc = 0.0
    if samples[-1] != polyline[-1]:
        samples.append(polyline[-1])
    return samples
