"""Cekirdek veri modelleri.

Hicbiri bir ORM modeli degildir; veritabani yoktur. Bu nesneler yalnizca
istek suresince bellekte yasar.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class RawCandidate(BaseModel):
    """Bir CandidateSource'un uretmek zorunda oldugu tek sey.

    `payload` kaynagin dondurdugu ham sozluktur; yorumlanmasi
    `app.sources.mapping` + `app.processing.normalize` isidir.
    """

    payload: dict[str, Any]
    source: str
    external_id: str | None = None


class Candidate(BaseModel):
    """Normalize edilmis aday."""

    external_id: str | None = None
    source: str = "unknown"

    full_name: str
    headline: str | None = None
    current_title: str | None = None
    current_company: str | None = None

    location_raw: str | None = None
    city: str | None = None
    country: str | None = None

    years_experience: float | None = None
    skills: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)

    profile_url: str | None = None
    fetched_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    #: Dedup icin kullanilan kimlik anahtari (normalize sirasinda doldurulur).
    identity_key: str = ""


class CriterionScore(BaseModel):
    """Tek bir kriterin skora katkisi — UI'da kirilim olarak gosterilir."""

    criterion: str
    weight: float
    ratio: float  # 0..1 arasi eslesme orani
    contribution: float
    note: str = ""

    @property
    def matched(self) -> bool:
        return self.ratio > 0


class ScoredCandidate(BaseModel):
    candidate: Candidate
    score: float
    breakdown: list[CriterionScore]
    eliminated: bool = False
    elimination_reason: str | None = None


class SearchStats(BaseModel):
    """Bir aramanin ozeti — sunumda 'ne oldu' sorusunun cevabi."""

    fetched: int = 0
    after_dedup: int = 0
    merged: int = 0
    eliminated: int = 0
    returned: int = 0
    duration_ms: int = 0
    source: str = ""
