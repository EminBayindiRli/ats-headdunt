import json

import pytest

from app.matching.criteria import SearchCriteria
from app.pipeline import run_search
from app.sources.base import SourceNotConfigured
from app.sources.file_source import FileSource

ROWS = [
    {
        "id": "1",
        "fullName": "Ada Lovelace",
        "headline": "Sr. Java Developer at Acme",
        "positions": [
            {
                "title": "Senior Java Developer",
                "companyName": "Acme",
                "startDate": "2017-01-01",
            }
        ],
        "location": "Istanbul, Türkiye",
        "skills": ["Java", "Spring Boot", "k8s"],
    },
    {
        # Ayni kisi, farkli kayit -> tekillestirilmeli
        "id": "1",
        "fullName": "Ada Lovelace",
        "location": "Istanbul, Türkiye",
        "skills": ["PostgreSQL"],
    },
    {
        "id": "2",
        "fullName": "Grace Hopper",
        "positions": [{"title": "Frontend Developer", "companyName": "Globex"}],
        "location": "Berlin, Germany",
        "skills": ["React", "TypeScript"],
    },
    {
        # Isimsiz kayit -> atlanmali
        "id": "3",
        "location": "Ankara",
    },
]


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(ROWS), encoding="utf-8")
    return FileSource(path)


@pytest.mark.asyncio
async def test_end_to_end_search(source):
    criteria = SearchCriteria(
        position="Java Developer",
        must_have_skills=["Java"],
        locations=["Istanbul"],
    )
    results, stats = await run_search(criteria, source)

    assert stats.fetched == 4  # dosyadaki tum satirlar okundu
    assert stats.merged == 1  # ayni Ada kaydi birlesti
    assert stats.after_dedup == 2  # isimsiz kayit elendi + merge
    assert stats.returned == 2
    assert stats.source == "file"

    # Java Developer arandi -> Ada ustte olmali
    assert results[0].candidate.full_name == "Ada Lovelace"
    assert results[0].score > results[1].score

    # Merge sirasinda diger kayittaki yetenek de tasindi
    assert "PostgreSQL" in results[0].candidate.skills


@pytest.mark.asyncio
async def test_strict_mode_filters(source):
    criteria = SearchCriteria(must_have_skills=["Java"], strict=True)
    results, stats = await run_search(criteria, source)

    assert stats.eliminated == 1  # Grace'te Java yok
    assert stats.returned == 1
    assert results[0].candidate.full_name == "Ada Lovelace"


@pytest.mark.asyncio
async def test_limit_is_respected(source):
    results, stats = await run_search(SearchCriteria(limit=1), source)
    assert stats.returned == 1
    assert len(results) == 1


@pytest.mark.asyncio
async def test_missing_file_raises_source_not_configured(tmp_path):
    source = FileSource(tmp_path / "yok.json")
    with pytest.raises(SourceNotConfigured, match="bulunamadı"):
        await run_search(SearchCriteria(), source)


@pytest.mark.asyncio
async def test_nothing_is_written_to_disk(source, tmp_path):
    """Motor calistiktan sonra dosya sisteminde yeni bir sey olusmamali."""
    before = set(tmp_path.iterdir())
    await run_search(SearchCriteria(position="Java"), source)
    assert set(tmp_path.iterdir()) == before
