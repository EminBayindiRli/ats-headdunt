"""Skorlama motoru — projenin cekirdegi.

Her aday 0-100 arasi bir puan alir ve puanin NEDEN o kadar oldugu kriter
kriter kaydedilir. Bu kirilim arayuzde birebir gosterilir; "bu aday neden
87 aldi?" sorusunun canli cevabidir.
"""

from __future__ import annotations

from rapidfuzz import fuzz

from app.matching.criteria import SearchCriteria
from app.models import Candidate, CriterionScore, ScoredCandidate
from app.processing.normalize import canonical_skill, canonical_title, fold, is_remote

#: Bulanik eslesmede bu esigin altindaki benzerlik "alakasiz" sayilir.
FUZZY_FLOOR = 60

#: Bir yetenegin eslesmis sayilmasi icin gereken en dusuk benzerlik.
SKILL_MATCH_THRESHOLD = 85

#: Tecrube araligi disinda kac yil sonra puan sifirlanir.
EXPERIENCE_TOLERANCE_YEARS = 3.0


def _rescale(score: float) -> float:
    """Ham benzerligi (0-100) tabana gore 0-1 araligina cevirir."""
    if score < FUZZY_FLOOR:
        return 0.0
    return (score - FUZZY_FLOOR) / (100 - FUZZY_FLOOR)


def _skill_present(wanted: str, candidate_skills: list[str]) -> bool:
    """Aranan yetenek adayin yetenekleri arasinda var mi?"""
    target = fold(canonical_skill(wanted))
    if not target:
        return False
    for skill in candidate_skills:
        current = fold(canonical_skill(skill))
        if current == target:
            return True
        if fuzz.token_set_ratio(target, current) >= SKILL_MATCH_THRESHOLD:
            return True
    return False


# --------------------------------------------------------------------------
# Kriterler
# --------------------------------------------------------------------------


def score_position(
    candidate: Candidate, criteria: SearchCriteria, weight: float
) -> CriterionScore:
    if not criteria.position:
        return CriterionScore(
            criterion="Pozisyon",
            weight=weight,
            ratio=1.0,
            contribution=weight,
            note="Kriter belirtilmedi, tam puan",
        )

    wanted = canonical_title(criteria.position)
    haystacks = [
        canonical_title(candidate.current_title),
        canonical_title(candidate.headline),
    ]
    best = max(
        (fuzz.token_set_ratio(wanted, h) for h in haystacks if h), default=0
    )
    ratio = _rescale(best)
    source = candidate.current_title or candidate.headline or "-"
    return CriterionScore(
        criterion="Pozisyon",
        weight=weight,
        ratio=ratio,
        contribution=round(weight * ratio, 2),
        note=f"'{source}' ~ '{criteria.position}' (benzerlik %{best:.0f})",
    )


def score_must_have(
    candidate: Candidate, criteria: SearchCriteria, weight: float
) -> tuple[CriterionScore, list[str]]:
    """Zorunlu yetenekler. Eksik olanlarin listesini de dondurur."""
    wanted = criteria.must_have_skills
    if not wanted:
        return (
            CriterionScore(
                criterion="Zorunlu yetenekler",
                weight=weight,
                ratio=1.0,
                contribution=weight,
                note="Zorunlu yetenek girilmedi, tam puan",
            ),
            [],
        )

    missing = [s for s in wanted if not _skill_present(s, candidate.skills)]
    found = len(wanted) - len(missing)
    ratio = found / len(wanted)
    note = f"{found}/{len(wanted)} eşleşti"
    if missing:
        note += " — eksik: " + ", ".join(missing)

    return (
        CriterionScore(
            criterion="Zorunlu yetenekler",
            weight=weight,
            ratio=ratio,
            contribution=round(weight * ratio, 2),
            note=note,
        ),
        missing,
    )


def score_nice_to_have(
    candidate: Candidate, criteria: SearchCriteria, weight: float
) -> CriterionScore:
    wanted = criteria.nice_to_have_skills
    if not wanted:
        return CriterionScore(
            criterion="Tercih edilen yetenekler",
            weight=weight,
            ratio=1.0,
            contribution=weight,
            note="Tercih edilen yetenek girilmedi, tam puan",
        )

    found = [s for s in wanted if _skill_present(s, candidate.skills)]
    ratio = len(found) / len(wanted)
    note = f"{len(found)}/{len(wanted)} eşleşti"
    if found:
        note += " — " + ", ".join(found)

    return CriterionScore(
        criterion="Tercih edilen yetenekler",
        weight=weight,
        ratio=ratio,
        contribution=round(weight * ratio, 2),
        note=note,
    )


def score_experience(
    candidate: Candidate, criteria: SearchCriteria, weight: float
) -> CriterionScore:
    low, high = criteria.min_years, criteria.max_years
    if low is None and high is None:
        return CriterionScore(
            criterion="Tecrübe",
            weight=weight,
            ratio=1.0,
            contribution=weight,
            note="Tecrübe kriteri girilmedi, tam puan",
        )

    years = candidate.years_experience
    if years is None:
        # Bilgi yoksa cezalandirma; notrle ve notu acikca yaz.
        return CriterionScore(
            criterion="Tecrübe",
            weight=weight,
            ratio=0.5,
            contribution=round(weight * 0.5, 2),
            note="Tecrübe bilgisi kaynakta yok — nötr puan",
        )

    if (low is None or years >= low) and (high is None or years <= high):
        return CriterionScore(
            criterion="Tecrübe",
            weight=weight,
            ratio=1.0,
            contribution=weight,
            note=f"{years} yıl — aralık içinde",
        )

    distance = (low - years) if (low is not None and years < low) else (
        years - high  # type: ignore[operator]
    )
    ratio = max(0.0, 1 - distance / EXPERIENCE_TOLERANCE_YEARS)
    return CriterionScore(
        criterion="Tecrübe",
        weight=weight,
        ratio=ratio,
        contribution=round(weight * ratio, 2),
        note=f"{years} yıl — aralık dışında ({distance:.1f} yıl sapma)",
    )


def score_location(
    candidate: Candidate, criteria: SearchCriteria, weight: float
) -> CriterionScore:
    if not criteria.locations:
        return CriterionScore(
            criterion="Lokasyon",
            weight=weight,
            ratio=1.0,
            contribution=weight,
            note="Lokasyon kriteri girilmedi, tam puan",
        )

    if criteria.remote_ok and is_remote(candidate.location_raw):
        return CriterionScore(
            criterion="Lokasyon",
            weight=weight,
            ratio=1.0,
            contribution=weight,
            note="Uzaktan çalışma — kabul edildi",
        )

    haystacks = [
        fold(x)
        for x in (candidate.city, candidate.country, candidate.location_raw)
        if x
    ]
    if not haystacks:
        return CriterionScore(
            criterion="Lokasyon",
            weight=weight,
            ratio=0.5,
            contribution=round(weight * 0.5, 2),
            note="Lokasyon bilgisi kaynakta yok — nötr puan",
        )

    best = 0
    for wanted in criteria.locations:
        target = fold(wanted)
        for haystack in haystacks:
            if target and target in haystack:
                best = 100
                break
            best = max(best, fuzz.partial_ratio(target, haystack))
        if best == 100:
            break

    ratio = _rescale(best)
    return CriterionScore(
        criterion="Lokasyon",
        weight=weight,
        ratio=ratio,
        contribution=round(weight * ratio, 2),
        note=f"'{candidate.location_raw or '-'}' (benzerlik %{best:.0f})",
    )


# --------------------------------------------------------------------------
# Toplam
# --------------------------------------------------------------------------


def score_candidate(
    candidate: Candidate, criteria: SearchCriteria
) -> ScoredCandidate:
    """Bir adayi skorlar ve kriter bazli kirilimi dondurur."""
    w = criteria.weights

    position = score_position(candidate, criteria, w.position)
    must_have, missing = score_must_have(candidate, criteria, w.must_have)
    nice_to_have = score_nice_to_have(candidate, criteria, w.nice_to_have)
    experience = score_experience(candidate, criteria, w.experience)
    location = score_location(candidate, criteria, w.location)

    breakdown = [position, must_have, nice_to_have, experience, location]

    total_weight = w.total()
    earned = sum(item.contribution for item in breakdown)
    score = round(100 * earned / total_weight, 1) if total_weight else 0.0

    eliminated = bool(criteria.strict and missing)
    reason = (
        "Zorunlu yetenek eksik: " + ", ".join(missing) if eliminated else None
    )

    return ScoredCandidate(
        candidate=candidate,
        score=score,
        breakdown=breakdown,
        eliminated=eliminated,
        elimination_reason=reason,
    )


def rank(
    candidates: list[Candidate], criteria: SearchCriteria
) -> tuple[list[ScoredCandidate], int]:
    """Tum adaylari skorlar, eleyip siralar. (sonuclar, elenen_sayisi)"""
    scored = [score_candidate(c, criteria) for c in candidates]
    eliminated = sum(1 for s in scored if s.eliminated)
    kept = [s for s in scored if not s.eliminated]
    kept.sort(key=lambda s: (-s.score, s.candidate.full_name))
    return kept[: criteria.limit], eliminated
