from datetime import date

from app.models import RawCandidate
from app.processing.normalize import (
    canonical_skill,
    canonical_title,
    fold,
    parse_date,
    parse_location,
    normalize,
    years_from_experience,
)
from app.sources.mapping import FieldMapping

MAPPING = FieldMapping(
    {
        "external_id": ["id"],
        "full_name": ["fullName", "firstName + lastName"],
        "current_title": ["title", "positions[0].title"],
        "current_company": ["company"],
        "location_raw": ["location"],
        "skills": ["skills"],
        "years_experience": ["yearsOfExperience"],
        "experience_list": ["positions"],
        "experience_date_fields": {"start": ["startDate"], "end": ["endDate"]},
    }
)


def test_fold_handles_turkish_dotted_i():
    assert fold("İstanbul") == fold("istanbul")
    assert fold("ISTANBUL") == fold("istanbul")


def test_canonical_skill_maps_aliases():
    assert canonical_skill("reactjs") == "React"
    assert canonical_skill("ReactJS") == "React"
    assert canonical_skill("k8s") == "Kubernetes"
    assert canonical_skill("AWS") == "AWS"  # kisaltma bozulmaz
    assert canonical_skill("C#") == "C#"


def test_canonical_title_expands_abbreviations():
    assert canonical_title("Sr. SWE") == "senior software engineer"
    assert canonical_title("Jr Dev") == "junior developer"


def test_parse_location_splits_city_country():
    assert parse_location("Istanbul, Türkiye") == ("Istanbul", "Türkiye")
    assert parse_location("Berlin") == ("Berlin", None)
    assert parse_location(None) == (None, None)


def test_parse_date_formats():
    assert parse_date("2021-03-15") == date(2021, 3, 15)
    assert parse_date("2021-03") == date(2021, 3, 1)
    assert parse_date("2021") == date(2021, 1, 1)
    assert parse_date({"year": 2020, "month": 6}) == date(2020, 6, 1)
    assert parse_date(2019) == date(2019, 1, 1)
    assert parse_date("garbage") is None
    assert parse_date(None) is None


def test_years_from_experience_merges_overlaps():
    """Cakisan iki donem ust uste sayilmamali."""
    entries = [
        {"startDate": "2015-01-01", "endDate": "2020-01-01"},
        {"startDate": "2018-01-01", "endDate": "2019-01-01"},  # ic ice
    ]
    years = years_from_experience(entries, ["startDate"], ["endDate"])
    assert years is not None
    assert 4.9 < years < 5.1


def test_years_from_experience_sums_separate_spans():
    entries = [
        {"startDate": "2010-01-01", "endDate": "2012-01-01"},
        {"startDate": "2015-01-01", "endDate": "2017-01-01"},
    ]
    years = years_from_experience(entries, ["startDate"], ["endDate"])
    assert years is not None
    assert 3.9 < years < 4.1


def test_normalize_builds_candidate():
    raw = RawCandidate(
        payload={
            "id": "abc",
            "fullName": "Ada Lovelace",
            "title": "Sr. Backend Engineer",
            "company": "Acme",
            "location": "Istanbul, Türkiye",
            "skills": ["reactjs", "React", "k8s"],
            "yearsOfExperience": 7,
        },
        source="file",
    )
    candidate = normalize(raw, MAPPING)

    assert candidate is not None
    assert candidate.full_name == "Ada Lovelace"
    assert candidate.city == "Istanbul"
    assert candidate.country == "Türkiye"
    assert candidate.years_experience == 7.0
    # reactjs ve React ayni kanonik ada dustugu icin tekillesti
    assert candidate.skills == ["React", "Kubernetes"]
    assert candidate.identity_key.startswith("ext:")


def test_normalize_skips_record_without_name():
    raw = RawCandidate(payload={"company": "Acme"}, source="file")
    assert normalize(raw, MAPPING) is None


def test_identity_key_falls_back_to_hash():
    raw = RawCandidate(
        payload={"fullName": "Ada Lovelace", "company": "Acme"}, source="file"
    )
    candidate = normalize(raw, MAPPING)
    assert candidate is not None
    assert candidate.identity_key.startswith("hash:")
