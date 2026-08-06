"""Arama boru hattinin orkestrasyonu.

    kaynak -> normalize -> dedup -> skorla/sirala -> sonuc

Hicbir adimda diske yazilmaz. Sonuc yalnizca cagirana dondurulur.
"""

from __future__ import annotations

import time

from app.config import settings
from app.matching.criteria import SearchCriteria
from app.matching.scorer import rank
from app.models import Candidate, ScoredCandidate, SearchStats
from app.processing.dedup import deduplicate
from app.processing.normalize import normalize
from app.sources.base import CandidateSource
from app.sources.mapping import load_mapping


async def run_search(
    criteria: SearchCriteria, source: CandidateSource
) -> tuple[list[ScoredCandidate], SearchStats]:
    started = time.perf_counter()
    mapping = load_mapping(str(settings.resolve(settings.mapping_file)))

    # 1) Kaynaktan ham kayitlari al ve normalize et.
    candidates: list[Candidate] = []
    fetched = 0
    async for raw in source.search(criteria):
        fetched += 1
        candidate = normalize(raw, mapping)
        if candidate is not None:  # ismi olmayan kayitlar atlanir
            candidates.append(candidate)

    # 2) Ayni kisiyi tekillestir.
    candidates, merged = deduplicate(candidates)

    # 3) Skorla, ele, sirala.
    scored, eliminated = rank(candidates, criteria)

    stats = SearchStats(
        fetched=fetched,
        after_dedup=len(candidates),
        merged=merged,
        eliminated=eliminated,
        returned=len(scored),
        duration_ms=int((time.perf_counter() - started) * 1000),
        source=source.capabilities.name,
    )
    return scored, stats
