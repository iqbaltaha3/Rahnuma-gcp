#!/usr/bin/env python3
"""
Rahnuma — Professional Travel Assistant
Baby Blue & Baby Pink Theme — Redesigned UI
"""

import streamlit as st
from streamlit_folium import st_folium

import api_client
import components
import map_view
from styles import CUSTOM_CSS  # Original CSS still used, but we override with our own

# ---------------------------------------------------------------------------
# Custom CSS — Baby Blue & Pink Travel Theme
# ---------------------------------------------------------------------------
TRAVEL_CSS = """
    <style>
        /* ---- Global ---- */
        * {
            box-sizing: border-box;
        }
        .stApp {
            background: #F5F9FF !important;
            font-family: 'Inter', 'Segoe UI', Roboto, sans-serif;
        }
        .block-container {
            padding-top: 1.2rem;
            padding-bottom: 1rem;
            max-width: 1200px;
        }

        /* ---- Sidebar ---- */
        .css-1d391kg, .css-1d391kg .css-1d391kg {
            background: #FFFFFFF0 !important;
            backdrop-filter: blur(2px);
            border-right: 1px solid #DCE8F5;
        }
        .sidebar-title {
            font-size: 1.8rem;
            font-weight: 800;
            color: #2A4B7C;
            text-align: center;
            margin-bottom: 1.5rem;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
        }
        .sidebar-title .pink {
            color: #B85C7A;
            background: rgba(255, 182, 193, 0.2);
            padding: 0 10px;
            border-radius: 30px;
        }
        .sidebar-section {
            background: #F8FAFF;
            border-radius: 16px;
            padding: 1rem 1.2rem;
            margin-bottom: 1.5rem;
            border: 1px solid #E0E7FF;
        }
        .sidebar-section h4 {
            font-size: 0.8rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #64748B;
            margin-bottom: 0.8rem;
            border-bottom: 1px solid #E2E8F0;
            padding-bottom: 0.4rem;
        }
        .tool-card {
            background: white;
            border-radius: 12px;
            padding: 0.6rem 0.9rem;
            margin-bottom: 0.6rem;
            border-left: 4px solid #A8D8EA;
            transition: all 0.15s ease;
            box-shadow: 0 1px 2px rgba(0,0,0,0.02);
        }
        .tool-card:hover {
            transform: translateX(3px);
            box-shadow: 0 4px 10px rgba(168, 216, 234, 0.2);
        }
        .tool-card .tool-name {
            font-weight: 600;
            font-size: 0.9rem;
            color: #1E2937;
            display: flex;
            align-items: center;
            gap: 6px;
        }
        .tool-card .tool-desc {
            font-size: 0.75rem;
            color: #475569;
            margin-top: 2px;
            line-height: 1.4;
        }
        .tool-card.pink {
            border-left-color: #FFB6C1;
        }
        .tool-card.purple {
            border-left-color: #C9A8EB;
        }
        .tool-card.green {
            border-left-color: #A8E6CF;
        }

        /* ---- Header ---- */
        .app-header {
            text-align: center;
            padding: 2rem 1rem 1.5rem 1rem;
            margin-bottom: 2rem;
            background: linear-gradient(135deg, #D4E8FF 0%, #FFE0ED 100%);
            border-radius: 30px;
            border: 1px solid #C5DFFF;
            box-shadow: 0 6px 20px rgba(168, 216, 234, 0.2);
        }
        .app-header .main-title {
            font-size: 3.5rem;
            font-weight: 800;
            color: #2A4B7C;
            letter-spacing: -0.02em;
            margin: 0;
            line-height: 1.2;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 12px;
            flex-wrap: wrap;
        }
        .app-header .main-title .pink {
            color: #B85C7A;
            background: rgba(255, 182, 193, 0.3);
            padding: 0 14px;
            border-radius: 40px;
            font-weight: 700;
        }
        .app-header .tagline {
            font-size: 1.2rem;
            color: #3A5A8A;
            margin-top: 0.2rem;
            font-weight: 400;
            letter-spacing: 0.04em;
            opacity: 0.9;
            font-style: italic;
        }
        .app-header .badge {
            display: inline-block;
            background: #FFB6C1;
            color: white;
            font-size: 0.7rem;
            font-weight: 700;
            padding: 0.2rem 1.2rem;
            border-radius: 30px;
            margin-top: 0.3rem;
            letter-spacing: 0.06em;
            text-transform: uppercase;
        }

        /* ---- Chat Input ---- */
        .stChatFloatingInput {
            max-width: 900px;
            margin: 0 auto;
        }
        .stChatFloatingInput > div > div {
            border-radius: 30px !important;
            border: 1px solid #D4E8FF !important;
            background: white;
            padding: 0.3rem 0.3rem 0.3rem 1.2rem;
            box-shadow: 0 2px 8px rgba(168, 216, 234, 0.15);
        }
        .stChatFloatingInput textarea {
            font-size: 0.95rem;
        }
        .stChatFloatingInput button {
            background: #FFB6C1 !important;
            border-radius: 30px !important;
            padding: 0.4rem 1.8rem !important;
            color: white !important;
            font-weight: 600 !important;
            border: none !important;
            transition: all 0.2s;
        }
        .stChatFloatingInput button:hover {
            background: #FF9EAB !important;
            transform: scale(1.02);
            box-shadow: 0 4px 12px rgba(255, 182, 193, 0.4);
        }

        /* ---- Chat Messages ---- */
        .stChatMessage {
            border-radius: 16px !important;
            padding: 0.9rem 1.2rem !important;
            margin-bottom: 0.8rem !important;
            border: 1px solid #E6EDFF;
            background: white;
        }
        .stChatMessage.user {
            background: #E8F0FE !important;
            border-color: #C5DFFF !important;
        }
        .stChatMessage.assistant {
            background: white !important;
            border-color: #E6EDFF !important;
        }

        /* ---- Route Cards ---- */
        .route-card {
            background: white;
            border-radius: 16px;
            padding: 1rem 1.2rem;
            border: 1px solid #E6EDFF;
            box-shadow: 0 2px 8px rgba(0,0,0,0.04);
            margin-bottom: 0.8rem;
        }
        .route-card h4 {
            color: #2A4B7C;
            margin-top: 0;
        }
        .route-card .meta {
            font-size: 0.85rem;
            color: #475569;
        }
        .route-card .highlight {
            font-weight: 600;
            color: #B85C7A;
        }

        /* ---- Place Card ---- */
        .place-card {
            background: white;
            border-radius: 16px;
            padding: 1.2rem 1.5rem;
            border: 1px solid #E6EDFF;
            box-shadow: 0 2px 8px rgba(0,0,0,0.04);
            margin-bottom: 1rem;
        }
        .place-card h3 {
            color: #2A4B7C;
            margin-top: 0;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .place-card .info {
            display: flex;
            flex-wrap: wrap;
            gap: 1rem;
            margin: 0.8rem 0;
        }
        .place-card .info-item {
            background: #F8FAFF;
            padding: 0.4rem 0.8rem;
            border-radius: 30px;
            font-size: 0.8rem;
            border: 1px solid #DCE8F5;
        }

        /* ---- Buttons ---- */
        .stButton button {
            background: white !important;
            border: 1px solid #D4E8FF !important;
            border-radius: 30px !important;
            color: #1E2937 !important;
            font-weight: 500 !important;
            transition: all 0.2s;
        }
        .stButton button:hover {
            background: #E8F0FE !important;
            border-color: #A8D8EA !important;
        }

        /* ---- Spinner ---- */
        .stSpinner > div {
            border-top-color: #FFB6C1 !important;
        }

        /* ---- Map Container ---- */
        .map-container {
            border-radius: 20px;
            overflow: hidden;
            border: 1px solid #DCE8F5;
            box-shadow: 0 4px 12px rgba(0,0,0,0.06);
            margin-bottom: 1.5rem;
        }

        /* ---- Responsive ---- */
        @media (max-width: 768px) {
            .app-header .main-title {
                font-size: 2.4rem;
            }
            .app-header .tagline {
                font-size: 1rem;
            }
        }
    </style>
"""

# ---------------------------------------------------------------------------
# App Logic (unchanged from original, only UI enhancements)
# ---------------------------------------------------------------------------

def init_session_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {"role": "assistant", "content": "Hi! Ask me to plan a route, or tell me a place you'd like to explore."}
        ]
    if "plan" not in st.session_state:
        st.session_state.plan = None
    if "explore" not in st.session_state:
        st.session_state.explore = None

def render_sidebar() -> None:
    with st.sidebar:
        st.markdown(
            """
            <div class="sidebar-title">
                🗺️ <span class="pink">Rahnuma</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            """
            <div class="sidebar-section">
                <h4>🛠️ Tools</h4>
            """,
            unsafe_allow_html=True,
        )

        # Tool cards
        tools = [
            {
                "icon": "🧭",
                "label": "Route Planner",
                "desc": "Get turn‑by‑turn directions with time, distance, and traffic insights.",
                "color": "",
            },
            {
                "icon": "📍",
                "label": "Place Explorer",
                "desc": "Discover detailed information about any location – history, attractions, and local tips.",
                "color": "pink",
            },
            {
                "icon": "💬",
                "label": "General Assistant",
                "desc": "Ask anything about travel, destinations, or general queries.",
                "color": "purple",
            },
        ]

        for tool in tools:
            st.markdown(
                f"""
                <div class="tool-card {tool['color']}">
                    <div class="tool-name">{tool['icon']} {tool['label']}</div>
                    <div class="tool-desc">{tool['desc']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("</div>", unsafe_allow_html=True)

        if st.button("Clear Chat", use_container_width=True):
            for key in ["messages", "plan", "explore"]:
                if key in st.session_state:
                    del st.session_state[key]
            st.rerun()

        st.markdown(
            """
            <div style="font-size: 0.65rem; color: #94A3B8; text-align: center; margin-top: 1.5rem;">
                Rahnuma v2.0 — Travel Intelligence
            </div>
            """,
            unsafe_allow_html=True,
        )

def render_header() -> None:
    st.markdown(
        """
        <div class="app-header">
            <div class="main-title">
                🗺️ <span class="pink">Rahnuma</span>
            </div>
            <div class="tagline">“Safar Khoobsurat hai Manzil se bhi”</div>
            <div class="badge">✨ Your Intelligent Travel Companion</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

def render_map() -> None:
    with st.container():
        st.markdown('<div class="map-container">', unsafe_allow_html=True)
        if st.session_state.explore:
            m = map_view.build_explore_map(st.session_state.explore)
            st_folium(m, width=None, height=500, key="explore_map")
        elif st.session_state.plan:
            m = map_view.build_route_map(st.session_state.plan)
            st_folium(m, width=None, height=500, key="route_map")
        else:
            m = map_view.build_default_map()
            st_folium(m, width=None, height=400, key="default_map")
        st.markdown('</div>', unsafe_allow_html=True)

def render_chat_history() -> None:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

def render_results() -> None:
    if st.session_state.explore:
        # Custom place card using HTML – we'll adapt components.render_place_card but style it
        # For simplicity we'll call the original but wrap with our CSS
        st.markdown('<div class="place-card">', unsafe_allow_html=True)
        components.render_place_card(st.session_state.explore)
        st.markdown('</div>', unsafe_allow_html=True)
        return

    plan = st.session_state.plan
    if not plan:
        return

    st.markdown("---")
    st.markdown("### 📊 Route Comparison")
    # We'll call components.render_route_cards but wrap in our own styling
    # They already produce nice cards, but we can add a container
    with st.container():
        components.render_route_cards(plan["routes"])
    st.markdown("### 🗺️ Segment Details")
    with st.container():
        components.render_segment_details(plan["routes"])

# --- The rest of the functions (handle_route_query, handle_explore_query, etc.) remain unchanged ---
# We'll copy them from the original to keep functionality identical.

def _handle_route_query(query: str) -> None:
    progress_placeholder = st.empty()
    status_placeholder = st.empty()
    progress_bar = progress_placeholder.progress(0, text="Starting...")
    status_placeholder.text("Initializing...")

    try:
        step_count = 0
        total_steps = 8
        final_plan = None

        for event in api_client.plan_route_stream(query):
            event_type = event.get("type")
            if event_type == "progress":
                msg = event.get("message", "")
                step_count += 1
                progress = min(step_count / total_steps, 0.95)
                progress_bar.progress(progress, text=msg)
                status_placeholder.text(msg)
            elif event_type == "result":
                final_plan = event.get("data")
                progress_bar.progress(1.0, text="Complete!")
                status_placeholder.empty()
                break
            elif event_type == "error":
                raise RuntimeError(event.get("message", "Unknown error"))

        if final_plan:
            st.session_state.messages.append({"role": "assistant", "content": final_plan["narrative"]})
            st.session_state.plan = final_plan
            st.session_state.explore = None
        else:
            st.session_state.messages.append({"role": "assistant", "content": "The route planning did not return a result. Please try again."})
            st.toast("No result received", icon="⚠️")

    except Exception as e:
        error_msg = f"Error: {e}"
        st.session_state.messages.append({"role": "assistant", "content": error_msg})
        st.toast(error_msg, icon="🚨")
    finally:
        progress_placeholder.empty()
        status_placeholder.empty()

def _handle_explore_query(query: str) -> None:
    with st.spinner("Looking into that place..."):
        try:
            place_data = api_client.explore_place(query)
            st.session_state.messages.append({"role": "assistant", "content": place_data["description"]})
            st.session_state.explore = place_data
            st.session_state.plan = None
        except Exception as e:
            error_msg = f"Error: {e}"
            st.session_state.messages.append({"role": "assistant", "content": error_msg})
            st.toast(error_msg, icon="🚨")

def _handle_general_query(query: str) -> None:
    with st.spinner("Thinking..."):
        try:
            reply = api_client.general_answer(query)
            st.session_state.messages.append({"role": "assistant", "content": reply})
        except Exception as e:
            st.session_state.messages.append({"role": "assistant", "content": f"Error: {e}"})

def handle_new_query(query: str) -> None:
    st.session_state.messages.append({"role": "user", "content": query})

    with st.spinner("Figuring out what you need..."):
        try:
            category = api_client.classify_query(query)
        except Exception:
            category = "route"

    if category == "explore":
        _handle_explore_query(query)
    elif category == "general":
        _handle_general_query(query)
    else:
        _handle_route_query(query)

    st.rerun()

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    st.set_page_config(page_title="Rahnuma Travel", page_icon="🗺️", layout="wide")
    st.markdown(TRAVEL_CSS, unsafe_allow_html=True)
    # Also apply original CSS? Better to override fully; we'll not import CUSTOM_CSS
    # but we keep the original components which might have their own styles; we'll trust our CSS.
    init_session_state()
    render_sidebar()
    render_header()
    render_map()

    # Clear chat button moved to sidebar, but we keep a small one in main?
    # We already have it in sidebar, so we can remove the one in main.
    # But the original had a button; we'll keep a small "New Chat" in main if needed.
    # For simplicity, we'll rely on sidebar.

    render_chat_history()
    render_results()

    prompt = st.chat_input("Ask about a route, a place, or anything travel...")
    if prompt:
        handle_new_query(prompt)

if __name__ == "__main__":
    main()