"""Arama sonuclari icin gecici bellek deposu.

VERITABANI YOKTUR. Sonuclar yalnizca sunucu surecinin RAM'inde, sinirli bir
sure tutulur ve TTL dolunca silinir. Sunucu kapandiginda hicbir iz kalmaz.

Bunun tek sebebi kullanilabilirliktir: sonuc listesinden bir adaya
tiklandiginda aramanin bastan calistirilmasi gerekmesin.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass

from app.matching.criteria import SearchCriteria
from app.models import ScoredCandidate, SearchStats


@dataclass
class SearchResult:
    id: str
    criteria: SearchCriteria
    candidates: list[ScoredCandidate]
    stats: SearchStats
    created_at: float

    def find(self, identity_key: str) -> ScoredCandidate | None:
        for item in self.candidates:
            if item.candidate.identity_key == identity_key:
                return item
        return None


class ResultStore:
    """TTL'li, surec ici, thread-safe sonuc deposu."""

    def __init__(self, ttl_seconds: int) -> None:
        self._ttl = ttl_seconds
        self._items: dict[str, SearchResult] = {}
        self._lock = threading.Lock()

    def _purge(self, now: float) -> None:
        """Suresi dolan kayitlari bellekten siler. (Kilit tutulurken cagrilir.)

        Karsilastirma `>=` cunku ttl=0 "hic tutma" anlamina gelmeli; ayrica
        dusuk cozunurluklu saatlerde gecen sure 0.0 olcelebilir.
        """
        expired = [
            key
            for key, item in self._items.items()
            if now - item.created_at >= self._ttl
        ]
        for key in expired:
            del self._items[key]

    def put(
        self,
        criteria: SearchCriteria,
        candidates: list[ScoredCandidate],
        stats: SearchStats,
    ) -> SearchResult:
        now = time.monotonic()
        result = SearchResult(
            id=uuid.uuid4().hex[:12],
            criteria=criteria,
            candidates=candidates,
            stats=stats,
            created_at=now,
        )
        with self._lock:
            self._purge(now)
            self._items[result.id] = result
        return result

    def get(self, search_id: str) -> SearchResult | None:
        now = time.monotonic()
        with self._lock:
            self._purge(now)
            return self._items.get(search_id)

    def clear(self) -> int:
        """Tum sonuclari bellekten siler. UI'daki 'Temizle' butonu icin."""
        with self._lock:
            count = len(self._items)
            self._items.clear()
        return count

    @property
    def size(self) -> int:
        with self._lock:
            self._purge(time.monotonic())
            return len(self._items)
