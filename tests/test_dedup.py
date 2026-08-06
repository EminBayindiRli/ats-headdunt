from app.models import Candidate
from app.processing.dedup import deduplicate


def make(**kwargs) -> Candidate:
    defaults = dict(full_name="Ada Lovelace", identity_key="hash:x")
    defaults.update(kwargs)
    return Candidate(**defaults)


def test_same_identity_key_merges():
    people = [
        make(identity_key="ext:1", current_company="Acme"),
        make(identity_key="ext:1", current_title="Engineer"),
    ]
    result, merged = deduplicate(people)

    assert len(result) == 1
    assert merged == 1
    # Bos alanlar diger kayittan dolduruldu
    assert result[0].current_company == "Acme"
    assert result[0].current_title == "Engineer"


def test_near_match_name_and_company_merges():
    people = [
        make(full_name="Ada Lovelace", current_company="Acme", identity_key="hash:a"),
        make(full_name="Lovelace Ada", current_company="Acme", identity_key="hash:b"),
    ]
    result, merged = deduplicate(people)
    assert len(result) == 1
    assert merged == 1


def test_different_people_stay_separate():
    people = [
        make(full_name="Ada Lovelace", current_company="Acme", identity_key="hash:a"),
        make(full_name="Grace Hopper", current_company="Globex", identity_key="hash:b"),
    ]
    result, merged = deduplicate(people)
    assert len(result) == 2
    assert merged == 0


def test_merge_unions_skills_without_duplicates():
    people = [
        make(identity_key="ext:1", skills=["Java", "Go"]),
        make(identity_key="ext:1", skills=["Go", "Python"]),
    ]
    result, _ = deduplicate(people)
    assert sorted(result[0].skills) == ["Go", "Java", "Python"]


def test_richer_record_wins_conflicts():
    poor = make(identity_key="ext:1", current_title="Dev")
    rich = make(
        identity_key="ext:1",
        current_title="Senior Developer",
        current_company="Acme",
        profile_url="https://example.com/x",
        skills=["Java", "Go", "Python"],
    )
    result, _ = deduplicate([poor, rich])
    assert result[0].current_title == "Senior Developer"


def test_empty_input():
    result, merged = deduplicate([])
    assert result == []
    assert merged == 0
