"""
NEW: the orchestrator's decision logic. Classifies a natural-language query
into one of a few categories so the orchestrator knows which tool to call.
LLM-based (understands ambiguous phrasing), with a regex fallback so a Groq
outage doesn't take down routing entirely.
"""
import json
import re
from config import GROQ_PARSE_MODEL
from services.narrative import call_groq_chat

CATEGORIES = ["route", "explore", "general"]

CLASSIFY_SYSTEM_PROMPT = f"""\
You are the front door of a route-planning and place-discovery app. Classify \
the user's request into exactly one category from this list: {CATEGORIES}.

- "route": the user wants to get from one place to another - directions, a \
  drive, a journey between two (or more) named locations. Look for the \
  underlying intent of travelling between places, not just literal words \
  like "from/to".
- "explore": the user wants to learn about or discover a single place - its \
  character, history, what's around, "tell me about X", "what's in X", \
  "explore X", "what's near X". This is about one place, not travel between two.
- "general": anything else - small talk, unrelated questions, or requests \
  this app can't help with.

Return ONLY a JSON object: {{"category": "<one label>"}}.
"""

# Regex fallback: fires only if the LLM call fails entirely.
_ROUTE_PATTERN = re.compile(r"\b(from|to|route|drive|directions|way to|get to)\b", re.IGNORECASE)
_EXPLORE_PATTERN = re.compile(r"\b(explore|tell me about|discover|what'?s (?:in|near|around))\b", re.IGNORECASE)


def classify_category(query: str) -> str:
    try:
        content = call_groq_chat(
            messages=[
                {"role": "system", "content": CLASSIFY_SYSTEM_PROMPT},
                {"role": "user", "content": f"User request: {query}"},
            ],
            model=GROQ_PARSE_MODEL,
            timeout=20,
            json_mode=True,
            temperature=0,
        )
        parsed = json.loads(content)
        category = parsed.get("category")
        if category in CATEGORIES:
            return category
    except Exception:
        pass

    if _ROUTE_PATTERN.search(query):
        return "route"
    if _EXPLORE_PATTERN.search(query):
        return "explore"
    return "general"
