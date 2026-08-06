"""Ham sozluk -> Candidate alan eslemesi.

Esleme kurallari `config/mapping.yaml` dosyasindan okunur; boylece yeni bir
veri kaynagi baglandiginda Python koduna dokunmadan uyarlanabilir.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_INDEX_RE = re.compile(r"^([^\[\]]+)((?:\[\d+\])+)$")


def _walk(data: Any, segment: str) -> Any:
    """Tek bir yol parcasini cozer. 'positions[0]' gibi indeksleri destekler."""
    match = _INDEX_RE.match(segment)
    if match:
        key, indexes = match.groups()
        data = data.get(key) if isinstance(data, dict) else None
        for raw_index in re.findall(r"\[(\d+)\]", indexes):
            if not isinstance(data, (list, tuple)):
                return None
            index = int(raw_index)
            if index >= len(data):
                return None
            data = data[index]
        return data

    if isinstance(data, dict):
        return data.get(segment)
    return None


def resolve_path(data: Any, path: str) -> Any:
    """'a.b[0].c' seklindeki bir yolu cozer. Bulunamazsa None."""
    current = data
    for segment in path.split("."):
        if current is None:
            return None
        current = _walk(current, segment.strip())
    return current


def _is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, dict, set)):
        return len(value) == 0
    return False


def resolve_expression(data: Any, expression: str) -> Any:
    """Bir esleme ifadesini cozer.

    '+' iceriyorsa parcalari bosluklarla birlestirir (ad + soyad gibi).
    Birlestirmede parcalarin en az biri dolu olmalidir.
    """
    if "+" not in expression:
        return resolve_path(data, expression)

    parts = [resolve_path(data, p.strip()) for p in expression.split("+")]
    texts = [str(p).strip() for p in parts if not _is_empty(p)]
    return " ".join(texts) if texts else None


def extract(data: Any, paths: list[str]) -> Any:
    """Aday yollari sirayla dener, ilk DOLU degeri dondurur."""
    for path in paths:
        value = resolve_expression(data, path)
        if not _is_empty(value):
            return value
    return None


def extract_list(data: Any, paths: list[str]) -> list[str]:
    """Liste bekleyen alanlar icin.

    Kaynak liste yerine virgullu tek string dondururse de calisir.
    Liste elemanlari sozluk ise 'name'/'title' gibi olasi anahtarlar denenir.
    """
    value = extract(data, paths)
    if value is None:
        return []

    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]

    if isinstance(value, (list, tuple)):
        out: list[str] = []
        for item in value:
            if isinstance(item, str) and item.strip():
                out.append(item.strip())
            elif isinstance(item, dict):
                label = extract(
                    item, ["name", "title", "skill", "school", "language"]
                )
                if label:
                    out.append(str(label).strip())
        return out

    return [str(value).strip()]


class FieldMapping:
    """`config/mapping.yaml` icerigini saran ince bir katman."""

    def __init__(self, rules: dict[str, Any]) -> None:
        self._rules = rules

    def paths(self, field: str) -> list[str]:
        value = self._rules.get(field, [])
        if isinstance(value, str):
            return [value]
        return list(value) if isinstance(value, list) else []

    def get(self, data: Any, field: str) -> Any:
        return extract(data, self.paths(field))

    def get_list(self, data: Any, field: str) -> list[str]:
        return extract_list(data, self.paths(field))

    def date_fields(self, side: str) -> list[str]:
        block = self._rules.get("experience_date_fields", {})
        if not isinstance(block, dict):
            return []
        value = block.get(side, [])
        return list(value) if isinstance(value, list) else [str(value)]


@lru_cache(maxsize=8)
def load_mapping(path: str) -> FieldMapping:
    """Esleme dosyasini okur ve onbellekler."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Alan esleme dosyasi bulunamadi: {file_path}")
    rules = yaml.safe_load(file_path.read_text(encoding="utf-8")) or {}
    return FieldMapping(rules)
