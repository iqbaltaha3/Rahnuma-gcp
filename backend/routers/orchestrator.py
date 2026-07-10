"""
NEW: the orchestrator. Its job is exactly what the pattern describes -
understand intent, then let the caller (or itself, for "general") reach the
right tool.

Route queries are classified here but NOT executed here - the existing
/plan/stream endpoint already gives the frontend a live progress bar for the
multi-step route pipeline, and duplicating that behind this endpoint would
either lose the progress UI or require re-plumbing SSE through a second
layer for no benefit. So the contract is:

  POST /orchestrator/classify -> {"category": "route" | "explore" | "general"}

and the caller dispatches:
  - "route"   -> GET  /plan/stream?query=...   (existing tool, unchanged)
  - "explore" -> POST /explore                  (new tool)
  - "general" -> POST /orchestrator/general      (this router, simple LLM reply)

This keeps each tool's endpoint independently callable/testable while still
having one place (this file) that owns the routing decision itself.
"""
from fastapi import APIRouter, HTTPException

from config import GROQ_ANALYSIS_MODEL
from models import ClassifyResponse, GeneralAnswer, PlanRequest
from services import query_router
from services.narrative import call_groq_chat

router = APIRouter(prefix="/orchestrator")

GENERAL_SYSTEM_PROMPT = (
    "You are RouteMind/Rahnuma's assistant. The user's request wasn't about "
    "planning a route or exploring a specific place. Answer briefly and "
    "helpfully, and if relevant, mention you can also plan routes between "
    "two places or describe what a specific place is like."
)


@router.post("/classify", response_model=ClassifyResponse)
def classify(request: PlanRequest) -> ClassifyResponse:
    category = query_router.classify_category(request.query)
    return ClassifyResponse(category=category)


@router.post("/general", response_model=GeneralAnswer)
def general(request: PlanRequest) -> GeneralAnswer:
    try:
        reply = call_groq_chat(
            messages=[{"role": "system", "content": GENERAL_SYSTEM_PROMPT}, {"role": "user", "content": request.query}],
            model=GROQ_ANALYSIS_MODEL, timeout=30, json_mode=False, temperature=0.7,
        )
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))
    return GeneralAnswer(message=reply)
