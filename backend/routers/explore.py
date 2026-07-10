"""Tool 2 endpoint: place discovery. Thin wrapper - all logic lives in
services/place_explorer.py."""
from fastapi import APIRouter, HTTPException

from models import PlaceExplorerResponse, PlanRequest
from services import place_explorer

router = APIRouter()


@router.post("/explore", response_model=PlaceExplorerResponse)
def explore(request: PlanRequest) -> PlaceExplorerResponse:
    try:
        return place_explorer.explore_place(request.query)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))
