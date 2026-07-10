"""Reusable Streamlit rendering pieces: route comparison cards and the
segment-detail expander. Each function renders directly to the page."""
import streamlit as st

ROUTE_COLOR_NAMES = ["blue", "orange", "green"]

# Short human labels for each routing strategy, shown as a badge on route cards.
STRATEGY_BADGES = {
    "default": "",
    "scenic_waypoint": "🌳 Scenic pick",
    "avoid_highways": "🛣️ No highways",
    "avoid_traffic_signals": "🚦 Fewer signals",
    "fallback_no_motorway": "🔀 Alternate path",
}


def render_route_cards(routes: list[dict]) -> None:
    cols = st.columns(len(routes))
    for i, route in enumerate(routes):
        with cols[i]:
            color_name = ROUTE_COLOR_NAMES[i % len(ROUTE_COLOR_NAMES)]
            es = route["elevation_summary"]
            terrain_line = ""
            if es.get("total_ascent_m") or es.get("total_descent_m"):
                terrain_line = f'<div style="font-size:0.75rem;color:#6c757d;">⛰️ +{es["total_ascent_m"]:.0f}m / -{es["total_descent_m"]:.0f}m</div>'
            badge = STRATEGY_BADGES.get(route.get("strategy", "default"), "")
            badge_line = f'<div style="font-size:0.75rem;color:#2b7a3d;font-weight:600;">{badge}</div>' if badge else ""
            st.markdown(f"""
            <div class="route-card">
                <div class="label">{color_name.capitalize()} route</div>
                <div class="value">{route['distance_km']:.1f} km · {route['duration_min']:.0f} min</div>
                <div style="font-size:0.8rem; color:#6c757d;">{len(route['segments'])} segments</div>
                {terrain_line}
                {badge_line}
            </div>
            """, unsafe_allow_html=True)


def render_segment_details(routes: list[dict]) -> None:
    with st.expander("🛣️ Segment Details", expanded=False):
        tab_labels = [ROUTE_COLOR_NAMES[i].capitalize() for i in range(len(routes))]
        tabs = st.tabs(tab_labels)
        for tab, route in zip(tabs, routes):
            with tab:
                steep_orders = set(route["elevation_summary"].get("steep_segment_orders", []))
                for seg in route["segments"]:
                    roads = ", ".join(seg["road_names"][:2]) if seg["road_names"] else "no named road"
                    speed_info = f"{seg['avg_speed_kmh']:.0f} km/h" if seg.get("avg_speed_kmh") else "N/A"
                    road_type = seg["road_type"] if seg["road_type"] != "unknown" else "road"
                    steep_tag = " ⛰️ steep" if seg["order"] in steep_orders else ""

                    with st.expander(f"Seg {seg['order']} – {seg['distance_km']:.2f} km | {road_type} | {speed_info}{steep_tag}"):
                        st.write(f"**Roads:** {roads}")
                        st.write(f"**Turns:** {seg['turn_count']} | **Traffic signals:** {seg['traffic_signal_count']}")
                        if seg["greenery_score"] > 0:
                            st.write(f"**Greenery:** {seg['greenery_score']}")
                        nonzero = {k: v for k, v in seg["poi_density"].items() if v > 0}
                        if nonzero:
                            st.write("**POI density:** " + " · ".join(f"{k}: {v}" for k, v in nonzero.items()))
                        if seg["pois"]:
                            names = ", ".join(p["name"] for p in seg["pois"][:4])
                            st.write(f"**Places:** {names}")

        # Weather/elevation samples along the route (NEW)
        for tab, route in zip(tabs, routes):
            with tab:
                points = route.get("enrichment_points", [])
                if points:
                    st.markdown("**Weather & elevation along the way:**")
                    for p in points:
                        w = p.get("weather")
                        weather_str = f", {w['condition']} {w['temperature_c']:.0f}°C" if w else ""
                        st.caption(f"Segment {p['segment_order']}: {p['elevation_m']:.0f}m{weather_str}")


# ------------------------------
# Place Explorer card (NEW - Tool 2)
# ------------------------------
EXPLORE_CATEGORY_LABELS = {
    "amenity": "Amenities", "shop": "Shops", "tourism": "Tourist spots",
    "leisure": "Leisure & parks", "historic": "Historic sites", "railway": "Transit",
    "natural": "Natural features", "waterway": "Waterways", "man_made": "Landmarks",
    "aeroway": "Airports", "public_transport": "Transit", "landuse": "Land use",
    "traffic_signals": "Traffic signals",
}


def render_place_card(place_data: dict) -> None:
    place = place_data["place"]
    st.markdown("---")

    img_url = place_data.get("web_image_url")
    cols = st.columns([1, 2]) if img_url else [st.container()]
    if img_url:
        with cols[0]:
            st.image(img_url, use_container_width=True)
        detail_col = cols[1]
    else:
        detail_col = cols[0]

    with detail_col:
        st.markdown(f"### 📍 {place['display_name']}")
        weather = place.get("weather")
        if weather:
            st.caption(f"{weather['condition']} · {weather['temperature_c']:.0f}°C")

        counts = place_data.get("category_counts", {})
        if counts:
            st.markdown("**Quick facts**")
            badge_line = " · ".join(f"{EXPLORE_CATEGORY_LABELS.get(k, k)}: {v}" for k, v in counts.items())
            st.caption(badge_line)

    if not place_data.get("poi_fetch_succeeded", True):
        st.caption("⚠️ Some nearby places couldn't be loaded.")
    if not place_data.get("web_search_succeeded", True):
        st.caption("⚠️ Current web context couldn't be loaded - description is based on map data only.")

    sources = place_data.get("sources", [])
    if sources:
        with st.expander("🔗 Sources", expanded=False):
            for s in sources:
                st.markdown(f"- [{s['title']}]({s['url']})")

    with st.expander(f"📍 {len(place_data.get('pois', []))} places nearby", expanded=False):
        for poi in place_data.get("pois", [])[:30]:
            if poi["category"] == "traffic_signals":
                continue
            st.write(f"**{poi['name']}** — {EXPLORE_CATEGORY_LABELS.get(poi['category'], poi['category'])}")
