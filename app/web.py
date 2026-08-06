"""HTML arayuzu."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.matching.criteria import SearchCriteria, Weights
from app.pipeline import run_search
from app.sources.base import SourceNotConfigured
from app.sources.registry import get_source

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def _split(raw: str | None) -> list[str]:
    """Virgul veya yeni satirla ayrilmis girdiyi listeye cevirir."""
    if not raw:
        return []
    parts = raw.replace("\n", ",").split(",")
    return [p.strip() for p in parts if p.strip()]


async def _source_badge() -> dict[str, object]:
    try:
        source = get_source()
    except SourceNotConfigured as exc:
        return {"ready": False, "message": str(exc), "name": "-"}
    ready, message = await source.health()
    return {
        "ready": ready,
        "message": message,
        "name": source.capabilities.name,
        "description": source.capabilities.description,
    }


@router.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "index.html",
        {"badge": await _source_badge(), "defaults": Weights()},
    )


@router.post("/search", response_class=HTMLResponse)
async def do_search(
    request: Request,
    position: str = Form(""),
    must_have: str = Form(""),
    nice_to_have: str = Form(""),
    min_years: str = Form(""),
    max_years: str = Form(""),
    locations: str = Form(""),
    remote_ok: bool = Form(False),
    strict: bool = Form(False),
    limit: int = Form(50),
) -> HTMLResponse:
    def _num(value: str) -> float | None:
        value = value.strip()
        try:
            return float(value) if value else None
        except ValueError:
            return None

    criteria = SearchCriteria(
        position=position,
        must_have_skills=_split(must_have),
        nice_to_have_skills=_split(nice_to_have),
        min_years=_num(min_years),
        max_years=_num(max_years),
        locations=_split(locations),
        remote_ok=remote_ok,
        strict=strict,
        limit=max(1, min(limit, 500)),
    )

    try:
        source = get_source()
        results, stats = await run_search(criteria, source)
    except SourceNotConfigured as exc:
        return templates.TemplateResponse(
            request,
            "not_connected.html",
            {"message": str(exc), "badge": await _source_badge()},
            status_code=503,
        )

    stored = request.app.state.store.put(criteria, results, stats)
    return RedirectResponse(f"/results/{stored.id}", status_code=303)


@router.get("/results/{search_id}", response_class=HTMLResponse)
async def results(request: Request, search_id: str) -> HTMLResponse:
    stored = request.app.state.store.get(search_id)
    if stored is None:
        return templates.TemplateResponse(
            request, "expired.html", {}, status_code=404
        )
    return templates.TemplateResponse(
        request,
        "results.html",
        {"result": stored, "badge": await _source_badge()},
    )


@router.get(
    "/results/{search_id}/{identity_key}", response_class=HTMLResponse
)
async def detail(
    request: Request, search_id: str, identity_key: str
) -> HTMLResponse:
    stored = request.app.state.store.get(search_id)
    if stored is None:
        return templates.TemplateResponse(
            request, "expired.html", {}, status_code=404
        )
    item = stored.find(identity_key)
    if item is None:
        return templates.TemplateResponse(
            request, "expired.html", {}, status_code=404
        )
    return templates.TemplateResponse(
        request,
        "detail.html",
        {"item": item, "result": stored, "badge": await _source_badge()},
    )


@router.post("/clear")
async def clear(request: Request) -> RedirectResponse:
    request.app.state.store.clear()
    return RedirectResponse("/", status_code=303)
