"""
RouteMind / Rahnuma - Streamlit frontend.

This file only handles UI: rendering the chat, the map, and the results.
Every piece of route logic (geocoding, routing, POIs, weather, elevation,
narrative) lives in the FastAPI backend and is reached through api_client.
Run with: streamlit run frontend/app.py
(backend must be running separately: uvicorn backend.main:app --port 8000)
"""
import streamlit as st
from streamlit_folium import st_folium

import api_client
import components
import map_view
from styles import CUSTOM_CSS


def init_session_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {"role": "assistant", "content": "Hi! Ask me to plan a route, or tell me a place you'd like to explore."}
        ]
    if "plan" not in st.session_state:
        st.session_state.plan = None
    if "explore" not in st.session_state:  # NEW: Tool 2 result, shown instead of/alongside plan
        st.session_state.explore = None


def render_header() -> None:
    st.markdown('<div class="title">Rahnuma</div>', unsafe_allow_html=True)
    st.markdown('<div class="tagline">"Safar Khoobsurat hai Manzil se bhi"</div>', unsafe_allow_html=True)
    st.markdown("""
        <div class="howto">
            <b>How to use:</b> Ask about a journey — e.g. <i>"How do I get from Okhla to Gurugram?"</i> —
            or ask to explore a place — e.g. <i>"Tell me about Connaught Place."</i><br>
            Rahnuma figures out which one you mean and shows the results on the map.
        </div>
    """, unsafe_allow_html=True)


def render_map() -> None:
    if st.session_state.explore:
        m = map_view.build_explore_map(st.session_state.explore)
        st_folium(m, width=None, height=500, key="explore_map")
    elif st.session_state.plan:
        m = map_view.build_route_map(st.session_state.plan)
        st_folium(m, width=None, height=500, key="route_map")
    else:
        m = map_view.build_default_map()
        st_folium(m, width=None, height=400, key="default_map")


def render_chat_history() -> None:
    for msg in st.session_state.messages:
        css_class = "assistant-msg" if msg["role"] == "assistant" else "user-msg"
        st.markdown(f'<div class="{css_class}">{msg["content"]}</div>', unsafe_allow_html=True)


def render_results() -> None:
    if st.session_state.explore:
        components.render_place_card(st.session_state.explore)
        return
    plan = st.session_state.plan
    if not plan:
        return
    st.markdown("---")
    st.markdown("### 📊 Route Comparison")
    components.render_route_cards(plan["routes"])
    components.render_segment_details(plan["routes"])


def _handle_route_query(query: str) -> None:
    """Existing route pipeline, unchanged - keeps its live progress bar."""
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
    """NEW: Tool 2 - Place Explorer."""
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
    """NEW: orchestrator's fallback for anything that isn't route/explore."""
    with st.spinner("Thinking..."):
        try:
            reply = api_client.general_answer(query)
            st.session_state.messages.append({"role": "assistant", "content": reply})
        except Exception as e:
            st.session_state.messages.append({"role": "assistant", "content": f"Error: {e}"})


def handle_new_query(query: str) -> None:
    """NEW: the orchestrator entrypoint - classifies intent, then dispatches
    to the matching tool. Each tool keeps its own UX (route keeps its
    progress bar; explore/general use a simple spinner)."""
    st.session_state.messages.append({"role": "user", "content": query})

    with st.spinner("Figuring out what you need..."):
        try:
            category = api_client.classify_query(query)
        except Exception:
            category = "route"  # if classification itself fails, default to the primary tool

    if category == "explore":
        _handle_explore_query(query)
    elif category == "general":
        _handle_general_query(query)
    else:
        _handle_route_query(query)

    st.rerun()


def main() -> None:
    st.set_page_config(page_title="Rahnuma", page_icon="🗺️", layout="wide")
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

    init_session_state()
    render_header()
    render_map()

    if st.button("Clear chat", key="clear_chat"):
        st.session_state.messages = [{"role": "assistant", "content": "Hi! Ask me to plan a route, or tell me a place you'd like to explore."}]
        st.session_state.plan = None
        st.session_state.explore = None
        st.rerun()

    render_chat_history()
    render_results()

    prompt = st.chat_input("Ask about a route...")
    if prompt:
        handle_new_query(prompt)


if __name__ == "__main__":
    main()