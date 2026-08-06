"""Dosya tabanli kaynak — notr veri giris noktasi.

Bu sinif hicbir yere baglanmaz, hicbir sey indirmez. Elinizdeki aday
kayitlarini (nasil elde edildigi sizin hukuki kararinizdir) motora
vermenin en yalin yoludur: bir JSON veya CSV dosyasi birakin, yeter.

Desteklenen bicimler:
  * JSON  : [{...}, {...}]  veya  {"items": [...]}  veya  {"results": [...]}
  * JSONL : her satirda bir JSON nesnesi
  * CSV   : basliklar alan adi olur; liste alanlari virgulle ayrilir
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, AsyncIterator, Iterable

from app.matching.criteria import SearchCriteria
from app.models import RawCandidate
from app.sources.base import (
    CandidateSource,
    SourceCapabilities,
    SourceNotConfigured,
)

_LIST_KEYS = ("items", "results", "data", "candidates", "profiles")


def _rows_from_json(text: str) -> list[dict[str, Any]]:
    data = json.loads(text)
    if isinstance(data, list):
        return [row for row in data if isinstance(row, dict)]
    if isinstance(data, dict):
        for key in _LIST_KEYS:
            value = data.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
        return [data]
    return []


def _rows_from_jsonl(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _rows_from_csv(text: str) -> list[dict[str, Any]]:
    reader = csv.DictReader(text.splitlines())
    return [dict(row) for row in reader]


def read_rows(path: Path) -> list[dict[str, Any]]:
    """Dosyayi okuyup sozluk listesine cevirir."""
    if not path.exists():
        raise SourceNotConfigured(
            f"Veri dosyası bulunamadı: {path}\n"
            "Bu projede bağlı bir sağlayıcı yoktur. Aday kayıtlarını içeren "
            "bir JSON/CSV dosyası oluşturup SOURCE_FILE ile gösterin "
            "(ayrıntılar için RAPOR.md)."
        )

    text = path.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise SourceNotConfigured(f"Veri dosyası boş: {path}")

    suffix = path.suffix.lower()
    try:
        if suffix == ".csv":
            return _rows_from_csv(text)
        if suffix in (".jsonl", ".ndjson"):
            return _rows_from_jsonl(text)
        return _rows_from_json(text)
    except json.JSONDecodeError as exc:
        raise SourceNotConfigured(
            f"Veri dosyası geçerli JSON değil: {path} ({exc})"
        ) from exc


class FileSource(CandidateSource):
    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    @property
    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            name="file",
            # Dosya hicbir kriteri kendi tarafinda filtreleyemez;
            # tum filtreleme ve skorlama motorda yapilir.
            server_side_filters=set(),
            max_results=None,
            description=f"Yerel dosya: {self._path.name}",
        )

    async def health(self) -> tuple[bool, str]:
        if not self._path.exists():
            return False, f"dosya yok: {self._path}"
        return True, f"hazır ({self._path.name})"

    async def search(
        self, criteria: SearchCriteria
    ) -> AsyncIterator[RawCandidate]:
        rows: Iterable[dict[str, Any]] = read_rows(self._path)
        for row in rows:
            yield RawCandidate(payload=row, source="file")
