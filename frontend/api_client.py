"""
The only module in the frontend that makes HTTP calls. Streamlit code should
never call requests.get/post directly - go through here so the backend URL
and error handling live in one place.
"""
import os
import requests
import json

BACKEND_URL = os.environ.get("ROUTEMIND_BACKEND_URL", "https://rahnuma-backend-462054131229.asia-south1.run.app")


def plan_route(query: str) -> dict:
    """Original blocking version (kept for compatibility)."""
    try:
        resp = requests.post(f"{BACKEND_URL}/plan", json={"query": query}, timeout=180)
    except requests.ConnectionError:
        raise RuntimeError(f"Could not reach the RouteMind backend at {BACKEND_URL}. Is it running?")

    if resp.status_code != 200:
        detail = resp.json().get("detail", resp.text) if resp.headers.get("content-type", "").startswith("application/json") else resp.text
        raise RuntimeError(detail)

    return resp.json()


def plan_route_stream(query: str):
    """
    Generator that yields parsed events from the SSE stream.
    Each event is a dict with keys: 'type' and either 'message' (progress),
    'data' (result), or 'message' (error).
    """
    url = f"{BACKEND_URL}/plan/stream"
    params = {"query": query}
    try:
        with requests.get(url, params=params, stream=True, timeout=600) as response:
            if response.status_code != 200:
                # Try to read error detail from JSON, else text
                try:
                    error_data = response.json()
                    detail = error_data.get("detail", response.text)
                except:
                    detail = response.text
                raise RuntimeError(f"Server returned {response.status_code}: {detail}")

            # Manually parse SSE events
            buffer = ""
            for chunk in response.iter_content(chunk_size=128, decode_unicode=True):
                if chunk:
                    buffer += chunk
                    # Split on double newline which separates events
                    while "\n\n" in buffer:
                        event_part, buffer = buffer.split("\n\n", 1)
                        # Each event can have multiple lines; we only care about data:
                        lines = event_part.strip().splitlines()
                        data_line = None
                        for line in lines:
                            if line.startswith("data:"):
                                data_line = line[len("data:"):].strip()
                                break
                        if data_line:
                            try:
                                event = json.loads(data_line)
                                yield event
                            except json.JSONDecodeError:
                                # Skip malformed events
                                continue

    except requests.ConnectionError:
        raise RuntimeError(f"Could not reach the backend at {BACKEND_URL}. Is it running?")
    except requests.Timeout:
        raise RuntimeError("The backend took too long to respond. Please try again later.")


def _post(path: str, query: str, timeout: int) -> dict:
    try:
        resp = requests.post(f"{BACKEND_URL}{path}", json={"query": query}, timeout=timeout)
    except requests.ConnectionError:
        raise RuntimeError(f"Could not reach the RouteMind backend at {BACKEND_URL}. Is it running?")

    if resp.status_code != 200:
        detail = resp.json().get("detail", resp.text) if resp.headers.get("content-type", "").startswith("application/json") else resp.text
        raise RuntimeError(detail)
    return resp.json()


def classify_query(query: str) -> str:
    """NEW: orchestrator - classifies a query as 'route' / 'explore' / 'general'
    so the frontend knows which tool to call next."""
    return _post("/orchestrator/classify", query, timeout=20)["category"]


def general_answer(query: str) -> str:
    """NEW: orchestrator's fallback tool for anything that isn't a route or
    place-explore request."""
    return _post("/orchestrator/general", query, timeout=30)["message"]


def explore_place(query: str) -> dict:
    """NEW: Tool 2 - Place Explorer."""
    return _post("/explore", query, timeout=60)
