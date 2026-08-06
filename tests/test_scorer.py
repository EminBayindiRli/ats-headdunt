import pytest

from app.matching.criteria import SearchCriteria
from app.matching.scorer import rank, score_candidate
from app.models import Candidate


def make(**kwargs) -> Candidate:
    defaults = dict(
        full_name="Test Aday",
        current_title="Senior Java Developer",
        current_company="Acme",
        location_raw="Istanbul, Türkiye",
        city="Istanbul",
        country="Türkiye",
        years_experience=7.0,
        skills=["Java", "Spring Boot", "Kubernetes"],
        identity_key="ext:test",
    )
    defaults.update(kwargs)
    return Candidate(**defaults)


CRITERIA = SearchCriteria(
    position="Senior Java Developer",
    must_have_skills=["Java", "Spring Boot"],
    nice_to_have_skills=["Kubernetes", "AWS"],
    min_years=5,
    max_years=10,
    locations=["Istanbul"],
)


def test_breakdown_sums_to_score():
    """Kirilimin toplami skora esit olmali — UI'da gosterilen sey bu."""
    result = score_candidate(make(), CRITERIA)
    earned = sum(b.contribution for b in result.breakdown)
    expected = round(100 * earned / CRITERIA.weights.total(), 1)
    assert result.score == expected


def test_strong_match_scores_high():
    result = score_candidate(make(), CRITERIA)
    assert result.score > 85


def test_missing_must_have_lowers_score():
    strong = score_candidate(make(), CRITERIA)
    weak = score_candidate(make(skills=["Java"]), CRITERIA)
    assert weak.score < strong.score


def test_strict_mode_eliminates_missing_must_have():
    strict = CRITERIA.model_copy(update={"strict": True})
    result = score_candidate(make(skills=["Java"]), strict)
    assert result.eliminated
    assert "Spring Boot" in (result.elimination_reason or "")


def test_non_strict_mode_keeps_candidate():
    result = score_candidate(make(skills=["Java"]), CRITERIA)
    assert not result.eliminated


def test_skill_alias_counts_as_match():
    """'k8s' yazan aday 'Kubernetes' kriterini karsilamali."""
    result = score_candidate(make(skills=["Java", "Spring Boot", "k8s"]), CRITERIA)
    nice = next(b for b in result.breakdown if b.criterion.startswith("Tercih"))
    assert nice.ratio >= 0.5


def test_experience_outside_range_decays():
    inside = score_candidate(make(years_experience=7), CRITERIA)
    outside = score_candidate(make(years_experience=1), CRITERIA)
    assert outside.score < inside.score


def test_unknown_experience_is_neutral_not_zero():
    result = score_candidate(make(years_experience=None), CRITERIA)
    exp = next(b for b in result.breakdown if b.criterion == "Tecrübe")
    assert exp.ratio == pytest.approx(0.5)
    assert "yok" in exp.note


def test_empty_criteria_gives_full_marks():
    result = score_candidate(make(), SearchCriteria())
    assert result.score == pytest.approx(100.0)


def test_rank_sorts_descending_and_applies_limit():
    candidates = [
        make(full_name="Zayif", skills=[], years_experience=1),
        make(full_name="Guclu"),
        make(full_name="Orta", skills=["Java"]),
    ]
    ranked, eliminated = rank(candidates, CRITERIA.model_copy(update={"limit": 2}))

    assert eliminated == 0
    assert len(ranked) == 2
    assert ranked[0].candidate.full_name == "Guclu"
    assert ranked[0].score >= ranked[1].score


def test_rank_reports_eliminated_count():
    strict = CRITERIA.model_copy(update={"strict": True})
    candidates = [make(full_name="Tam"), make(full_name="Eksik", skills=["Java"])]
    ranked, eliminated = rank(candidates, strict)
    assert eliminated == 1
    assert len(ranked) == 1
