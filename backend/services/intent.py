"""
NEW (Tier 2): classifies what kind of route the user actually wants, using
the LLM's understanding of natural language rather than keyword matching.
"I want a peaceful drive", "avoid the highway please", "quickest way there",
"take me somewhere with fewer traffic lights" should all be classified
correctly even though none of them use the literal label word.
"""
import json
from config import GROQ_PARSE_MODEL, INTENT_LABELS
from services.narrative import call_groq_chat

INTENT_SYSTEM_PROMPT = f"""\
You are classifying what kind of driving route a user wants, based on how \
they phrase their request. Choose exactly one label from this list: \
{INTENT_LABELS}.

Guidance (use your understanding of meaning and tone, not literal keyword \
matching):
- "fastest": no stated preference, or explicitly wants speed/shortest time.
- "scenic": wants a pleasant, peaceful, green, quiet, relaxing, or scenic \
  journey - even if they don't use those exact words (e.g. "I'm not in a \
  rush, just want a nice drive" implies scenic).
- "avoid_highways": wants to stay off highways/motorways/expressways, or \
  wants a slower/local-roads experience, or mentions disliking highway \
  driving.
- "avoid_traffic_signals": wants a smoother drive with fewer stops, fewer \
  traffic lights/signals, or fewer intersections.

If the request is ambiguous or gives no signal either way, choose "fastest".

Return ONLY a JSON object: {{"intent": "<one label>", "reasoning": "<one short sentence>"}}.
"""


def classify_intent(query: str) -> str:
    """Returns one of INTENT_LABELS. Falls back to 'fastest' on any failure -
    intent classification should never block the rest of the pipeline."""
    try:
        content = call_groq_chat(
            messages=[
                {"role": "system", "content": INTENT_SYSTEM_PROMPT},
                {"role": "user", "content": f"User request: {query}"},
            ],
            model=GROQ_PARSE_MODEL,
            timeout=30,
            json_mode=True,
            temperature=0,
        )
        parsed = json.loads(content)
        intent = parsed.get("intent")
        if intent in INTENT_LABELS:
            return intent
    except Exception:
        pass
    return "fastest"
