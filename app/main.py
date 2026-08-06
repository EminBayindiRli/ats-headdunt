"""FastAPI uygulamasi.

Onemli: Bu uygulama hicbir veri saklamaz ve hicbir dis servise baglanmaz.
Aday verisi yerel bir dosyadan okunur; sonuclar yalnizca surec bellegindedir
ve TTL dolunca silinir. Gerekce ve alternatifler icin RAPOR.md.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import router as api_router
from app.config import settings
from app.store import ResultStore
from app.web import router as web_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.store = ResultStore(ttl_seconds=settings.result_ttl_seconds)
    yield
    app.state.store.clear()


app = FastAPI(
    title="Aday Eslestirme Motoru",
    description=(
        "Kriterlere gore aday normalize eden, tekillestiren ve skorlayan "
        "motor. Bagli bir veri saglayicisi yoktur; veri girisi "
        "`CandidateSource` arayuzu uzerinden yapilir."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(api_router)
app.include_router(web_router)


@app.get("/health", tags=["ops"])
async def health() -> dict[str, object]:
    return {
        "status": "ok",
        "persistence": "none",
        "results_in_memory": app.state.store.size,
    }
