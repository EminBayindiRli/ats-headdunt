import json

import pytest

from app.matching.criteria import SearchCriteria
from app.sources.base import SourceNotConfigured
from app.sources.file_source import FileSource, read_rows


async def collect(source):
    return [raw async for raw in source.search(SearchCriteria())]


def test_reads_plain_json_array(tmp_path):
    path = tmp_path / "a.json"
    path.write_text(json.dumps([{"name": "Ada"}]), encoding="utf-8")
    assert read_rows(path) == [{"name": "Ada"}]


def test_reads_wrapped_json_object(tmp_path):
    path = tmp_path / "a.json"
    path.write_text(json.dumps({"items": [{"name": "Ada"}]}), encoding="utf-8")
    assert read_rows(path) == [{"name": "Ada"}]


def test_reads_jsonl(tmp_path):
    path = tmp_path / "a.jsonl"
    path.write_text('{"name": "Ada"}\n\n{"name": "Grace"}\n', encoding="utf-8")
    assert read_rows(path) == [{"name": "Ada"}, {"name": "Grace"}]


def test_reads_csv(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("name,city\nAda,Istanbul\n", encoding="utf-8")
    assert read_rows(path) == [{"name": "Ada", "city": "Istanbul"}]


def test_missing_file_message_is_actionable(tmp_path):
    with pytest.raises(SourceNotConfigured) as exc:
        read_rows(tmp_path / "yok.json")
    assert "RAPOR.md" in str(exc.value)


def test_empty_file_raises(tmp_path):
    path = tmp_path / "a.json"
    path.write_text("   ", encoding="utf-8")
    with pytest.raises(SourceNotConfigured, match="boş"):
        read_rows(path)


def test_invalid_json_raises(tmp_path):
    path = tmp_path / "a.json"
    path.write_text("{bozuk", encoding="utf-8")
    with pytest.raises(SourceNotConfigured, match="geçerli JSON değil"):
        read_rows(path)


@pytest.mark.asyncio
async def test_search_yields_raw_candidates(tmp_path):
    path = tmp_path / "a.json"
    path.write_text(json.dumps([{"name": "Ada"}]), encoding="utf-8")
    rows = await collect(FileSource(path))
    assert len(rows) == 1
    assert rows[0].source == "file"
    assert rows[0].payload == {"name": "Ada"}


@pytest.mark.asyncio
async def test_health_reports_missing_file(tmp_path):
    ready, message = await FileSource(tmp_path / "yok.json").health()
    assert not ready
    assert "dosya yok" in message


def test_capabilities_declare_no_server_side_filtering(tmp_path):
    caps = FileSource(tmp_path / "a.json").capabilities
    assert caps.name == "file"
    assert caps.server_side_filters == set()
