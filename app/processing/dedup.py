"""Ayni aday birden fazla kez geldiginde tekillestirme.

Veritabani olmadigi icin bu islem tek bir arama sonucu icinde, bellekte
calisir. Iki asama vardir:
  1. Kimlik anahtari birebir ayni mi?
  2. Degilse, isim + sirket benzerligi esigin uzerinde mi? (rapidfuzz)
"""

from __future__ import annotations

from rapidfuzz import fuzz

from app.models import Candidate
from app.processing.normalize import fold

#: Isim+sirket benzerliginin ayni kisi sayilmasi icin gereken en dusuk skor.
NEAR_MATCH_THRESHOLD = 92

#: Zenginlik hesabinda bakilan alanlar.
_RICHNESS_FIELDS = (
    "headline",
    "current_title",
    "current_company",
    "location_raw",
    "profile_url",
    "years_experience",
)


def _richness(candidate: Candidate) -> int:
    """Kaydin ne kadar dolu oldugunu olcer; merge'de zengin olan kazanir."""
    score = sum(
        1 for field in _RICHNESS_FIELDS if getattr(candidate, field) is not None
    )
    return score + len(candidate.skills) + len(candidate.education)


def _match_text(candidate: Candidate) -> str:
    return fold(f"{candidate.full_name} {candidate.current_company or ''}")


def merge(primary: Candidate, other: Candidate) -> Candidate:
    """Iki kaydi birlestirir: bos alanlari doldurur, yetenekleri birlestirir."""
    merged = primary.model_copy(deep=True)

    for field in _RICHNESS_FIELDS + ("external_id", "city", "country"):
        if getattr(merged, field) is None:
            setattr(merged, field, getattr(other, field))

    for list_field in ("skills", "languages", "education"):
        seen = {fold(x) for x in getattr(merged, list_field)}
        for item in getattr(other, list_field):
            if fold(item) not in seen:
                seen.add(fold(item))
                getattr(merged, list_field).append(item)

    return merged


def deduplicate(
    candidates: list[Candidate],
) -> tuple[list[Candidate], int]:
    """Tekillestirilmis liste ve birlestirme sayisini dondurur."""
    by_key: dict[str, int] = {}
    result: list[Candidate] = []
    merge_count = 0

    for candidate in candidates:
        # 1) Birebir kimlik eslesmesi
        index = by_key.get(candidate.identity_key)

        # 2) Yakin eslesme (isim + sirket)
        if index is None:
            text = _match_text(candidate)
            for i, existing in enumerate(result):
                score = fuzz.token_sort_ratio(text, _match_text(existing))
                if score >= NEAR_MATCH_THRESHOLD:
                    index = i
                    break

        if index is None:
            by_key[candidate.identity_key] = len(result)
            result.append(candidate)
            continue

        winner, loser = (
            (result[index], candidate)
            if _richness(result[index]) >= _richness(candidate)
            else (candidate, result[index])
        )
        result[index] = merge(winner, loser)
        by_key[candidate.identity_key] = index
        by_key[result[index].identity_key] = index
        merge_count += 1

    return result, merge_count
