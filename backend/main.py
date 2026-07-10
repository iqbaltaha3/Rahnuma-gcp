"""FastAPI entrypoint. Run with: uvicorn main:app --reload --port 8000 (from inside backend/)"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import explore, orchestrator, route_planner

app = FastAPI(title="RouteMind API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Streamlit runs on a different port locally
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(route_planner.router)
app.include_router(explore.router)
app.include_router(orchestrator.router)


@app.get("/health")
def health():
    return {"status": "ok"}
