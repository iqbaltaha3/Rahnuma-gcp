"""Builds the Folium map from the plan response. No business logic here -
just turns already-computed data into map layers."""
import folium

ROUTE_COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c"]

POI_CATEGORY_COLORS = {
    "amenity": "#d62728", "shop": "#e377c2", "tourism": "#1f77b4",
    "leisure": "#2ca02c", "historic": "#8c564b", "railway": "#7f7f7f",
    "natural": "#17becf", "waterway": "#0b5394", "man_made": "#ff7f0e",
    "aeroway": "#9467bd", "public_transport": "#7f7f7f", "landuse": "#8c564b",
    "traffic_signals": "#d62728",
}


def build_route_map(plan: dict) -> folium.Map:
    routes = plan["routes"]
    first_poly = routes[0]["polyline"]
    center = first_poly[len(first_poly) // 2]
    m = folium.Map(location=center, zoom_start=12, tiles="cartodbpositron")

    for i, route in enumerate(routes):
        color = ROUTE_COLORS[i % len(ROUTE_COLORS)]
        folium.PolyLine(locations=route["polyline"], color=color, weight=5, opacity=0.9).add_to(m)

        # Mark steep stretches flagged by the elevation summary (NEW)
        steep_orders = set(route["elevation_summary"].get("steep_segment_orders", []))
        if steep_orders:
            for seg in route["segments"]:
                if seg["order"] in steep_orders:
                    folium.CircleMarker(
                        location=seg["end"], radius=6, color="#8b0000",
                        fill=True, fillColor="#8b0000", fillOpacity=0.6,
                        popup=f"Steep stretch near segment {seg['order']}",
                    ).add_to(m)

    origin, destination = plan["origin"], plan["destination"]
    folium.Marker(location=[origin["lat"], origin["lon"]], popup="Origin",
                  icon=folium.Icon(color="green", icon="flag", prefix="fa")).add_to(m)
    folium.Marker(location=[destination["lat"], destination["lon"]], popup="Destination",
                  icon=folium.Icon(color="red", icon="flag-checkered", prefix="fa")).add_to(m)

    for poi in plan.get("all_pois", []):
        color = POI_CATEGORY_COLORS.get(poi["category"], "#333333")
        folium.CircleMarker(
            location=[poi["lat"], poi["lon"]], radius=4, color=color,
            fill=True, fillColor=color, fillOpacity=0.8, popup=poi["name"],
        ).add_to(m)

    return m


def build_explore_map(place_data: dict) -> folium.Map:
    """NEW: Tool 2 map - boundary polygon (if available) + all POIs, color-coded."""
    place = place_data["place"]
    m = folium.Map(location=[place["lat"], place["lon"]], zoom_start=15, tiles="cartodbpositron")

    boundary = place_data.get("boundary") or []
    if boundary:
        folium.Polygon(
            locations=boundary, color="#4f8bfa", weight=2,
            fill=True, fillColor="#4f8bfa", fillOpacity=0.12,
        ).add_to(m)
    else:
        # No polygon available - still center a marker so the place is visible.
        folium.Marker(
            location=[place["lat"], place["lon"]], popup=place["display_name"],
            icon=folium.Icon(color="blue", icon="map-pin", prefix="fa"),
        ).add_to(m)

    for poi in place_data.get("pois", []):
        color = POI_CATEGORY_COLORS.get(poi["category"], "#333333")
        folium.CircleMarker(
            location=[poi["lat"], poi["lon"]], radius=5, color=color,
            fill=True, fillColor=color, fillOpacity=0.85, popup=poi["name"],
        ).add_to(m)

    return m


def build_default_map() -> folium.Map:
    return folium.Map(location=[20, 0], zoom_start=2, tiles="cartodbpositron")
