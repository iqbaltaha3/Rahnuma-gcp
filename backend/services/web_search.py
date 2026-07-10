"""
NEW: replaces the old Wikipedia summary lookup. Wikipedia is static and
often stale for "what's happening / what's it like right now" questions -
Tavily gives us live web search results (news, blogs, official sites,
review aggregators), which is what "current developments around the place"
actually needs.

Kept intentionally thin: one function that returns a short answer, a list
of (title, url, content-snippet) results to ground the LLM description in,
and an image URL if Tavily's image search turns one up. All best-effort -
a Tavily outage degrades to "no web context" rather than failing the request.
"""
from typing import List, Optional, Tuple, TypedDict
import requests
from config import TAVILY_SEARCH_URL, get_tavily_api_key


class SearchResult(TypedDict):
    title: str
    url: str
    content: str


def search_place(place: str, max_results: int = 5) -> Tuple[Optional[str], List[SearchResult], Optional[str]]:
    """Returns (tavily_answer, results, image_url). All fields may be
    None/empty if the search fails or turns up nothing."""
    try:
        resp = requests.post(
            TAVILY_SEARCH_URL,
            json={
                "api_key": get_tavily_api_key(),
                "query": f"{place} - what it's known for, current highlights, recent news",
                "search_depth": "basic",
                "include_answer": True,
                "include_images": True,
                "max_results": max_results,
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return None, [], None

    answer = data.get("answer")
    results: List[SearchResult] = [
        {"title": r.get("title", ""), "url": r.get("url", ""), "content": r.get("content", "")}
        for r in data.get("results", [])
    ]
    images = data.get("images") or []
    image_url = images[0] if images else None
    if isinstance(image_url, dict):  # Tavily can return {"url": ...} objects depending on API version
        image_url = image_url.get("url")

    return answer, results, image_url
