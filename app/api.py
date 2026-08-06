"""JSON API.

Not: Hicbir uc nokta veri saklamaz. `/api/search` sonucu bellekte gecici
bir kimlikle tutulur (TTL doldugunda silinir); kalici kayit yoktur.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.matching.criteria import SearchCriteria
from app.models import ScoredCandidate, SearchStats
from app.pipeline import run_search
from app.sources.base import SourceNotConfigured
from app.sources.registry import available_sources, get_source
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["search"])


class SearchResponse(BaseModel):
    search_id: str
    stats: SearchStats
    results: list[ScoredCandidate]


class SourceStatus(BaseModel):
    name: str
    ready: bool
    message: str
    description: str
    registered: list[str]


@router.get("/source", response_model=SourceStatus)
async def source_status() -> SourceStatus:
    """Aktif kaynagin durumu. UI'daki kaynak rozetini besler."""
    try:
        source = get_source()
    except SourceNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    ready, message = await source.health()
    caps = source.capabilities
    return SourceStatus(
        name=caps.name,
        ready=ready,
        message=message,
        description=caps.description,
        registered=available_sources(),
    )


@router.post("/search", response_model=SearchResponse)
async def search(criteria: SearchCriteria, request: Request) -> SearchResponse:
    try:
        source = get_source()
        results, stats = await run_search(criteria, source)
    except SourceNotConfigured as exc:
        # Kaynak bagli degil: bu projede beklenen durum, 503 ile acikca soyle.
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    stored = request.app.state.store.put(criteria, results, stats)
    return SearchResponse(
        search_id=stored.id, stats=stored.stats, results=stored.candidates
    )


@router.get("/searches/{search_id}", response_model=SearchResponse)
async def get_search(search_id: str, request: Request) -> SearchResponse:
    stored = request.app.state.store.get(search_id)
    if stored is None:
        raise HTTPException(
            status_code=404,
            detail="Sonuc bulunamadi veya bellekteki suresi doldu.",
        )
    return SearchResponse(
        search_id=stored.id, stats=stored.stats, results=stored.candidates
    )


@router.delete("/memory")
async def clear_memory(request: Request) -> dict[str, int]:
    """Bellekteki tum arama sonuclarini siler."""
    return {"cleared": request.app.state.store.clear()}
