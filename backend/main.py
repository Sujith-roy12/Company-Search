

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

try:
    from backend.search_engine import CompanySearchEngine
except ImportError:  # Allows running directly from inside backend/
    from search_engine import CompanySearchEngine


PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"

app = FastAPI(
    title="Company Search API",
    description="Typo-tolerant Indian company registry search over company.csv",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

engine = CompanySearchEngine()


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "total_companies": len(engine.records),
    }


@app.get("/api/filters")
def get_filters() -> dict:
    return {
        "states": engine.states,
        "statuses": engine.statuses,
        "total_companies": len(engine.records),
    }


@app.get("/api/search")
def search_companies(
    q: str = Query(default="", description="Company name, former name, or CIN"),
    state: str | None = Query(default=None, description="Exact state filter"),
    status: str | None = Query(default=None, description="Exact status filter"),
    limit: int = Query(default=50, ge=1, le=100, description="Max results to return"),
) -> dict:
    return engine.search(query=q, state=state, status=status, limit=limit)


# Serve frontend assets when frontend/ is populated
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/", include_in_schema=False)
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return JSONResponse(
        {
            "message": "Company Search API is running. Add frontend/index.html or test /api/search.",
            "docs": "/docs",
        }
    )