"""Ham kayit -> Candidate donusumu.

Burasi kaynaktan bagimsizdir: hangi saglayici baglanirsa baglansin, ham
sozluk `config/mapping.yaml` uzerinden okunur ve ayni temizlik uygulanir.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date
from typing import Any

from app.models import Candidate, RawCandidate
from app.sources.mapping import FieldMapping

# --------------------------------------------------------------------------
# Sozlukler
# --------------------------------------------------------------------------

#: Ayni yetenegin farkli yazimlari -> kanonik ad.
SKILL_ALIASES: dict[str, str] = {
    "reactjs": "React",
    "react.js": "React",
    "react js": "React",
    "nodejs": "Node.js",
    "node": "Node.js",
    "node js": "Node.js",
    "js": "JavaScript",
    "ts": "TypeScript",
    "py": "Python",
    "golang": "Go",
    "c sharp": "C#",
    "csharp": "C#",
    "dotnet": ".NET",
    ".net core": ".NET",
    "asp.net": ".NET",
    "springboot": "Spring Boot",
    "spring-boot": "Spring Boot",
    "k8s": "Kubernetes",
    "postgres": "PostgreSQL",
    "postgre": "PostgreSQL",
    "ms sql": "SQL Server",
    "mssql": "SQL Server",
    "aws cloud": "AWS",
    "amazon web services": "AWS",
    "gcp": "Google Cloud",
    "google cloud platform": "Google Cloud",
    "ci/cd": "CI/CD",
    "restful": "REST",
    "rest api": "REST",
    "html5": "HTML",
    "css3": "CSS",
}

#: Unvanlardaki kisaltmalar -> acik hali.
TITLE_ALIASES: dict[str, str] = {
    "sr": "senior",
    "sr.": "senior",
    "jr": "junior",
    "jr.": "junior",
    "swe": "software engineer",
    "sde": "software engineer",
    "dev": "developer",
    "eng": "engineer",
    "mgr": "manager",
    "arch": "architect",
    "fs": "full stack",
    "fullstack": "full stack",
    "backend": "back end",
    "frontend": "front end",
}

#: Uzaktan calismayi belirten ifadeler.
REMOTE_HINTS = {"remote", "uzaktan", "anywhere", "distributed", "hybrid"}

_WS_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\s#\.\+/-]", re.UNICODE)


# --------------------------------------------------------------------------
# Metin yardimcilari
# --------------------------------------------------------------------------


def fold(text: str) -> str:
    """Buyuk/kucuk ve aksan farklarini kaldirir. Turkce 'I' sorununu da coz."""
    if not text:
        return ""
    text = text.replace("İ", "i").replace("I", "i").replace("ı", "i")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return _WS_RE.sub(" ", text.casefold()).strip()


def canonical_skill(raw: str) -> str:
    """Bir yetenek adini kanonik hale getirir."""
    cleaned = _WS_RE.sub(" ", str(raw).strip(" .,;|/"))
    if not cleaned:
        return ""
    alias = SKILL_ALIASES.get(fold(cleaned))
    if alias:
        return alias
    # Zaten dogru yazilmis kisaltmalari (AWS, SQL, C#) bozmadan birak.
    if cleaned.isupper() or any(ch in cleaned for ch in "#.+"):
        return cleaned
    return cleaned.title() if cleaned.islower() else cleaned


def canonical_title(raw: str | None) -> str:
    """Unvani karsilastirmaya uygun sade bir metne cevirir."""
    if not raw:
        return ""
    text = fold(_PUNCT_RE.sub(" ", raw))
    words = [TITLE_ALIASES.get(w, w) for w in text.split()]
    return _WS_RE.sub(" ", " ".join(words)).strip()


def parse_location(raw: str | None) -> tuple[str | None, str | None]:
    """'Istanbul, Turkiye' -> ('Istanbul', 'Turkiye'). Sehir/ulke tahmini."""
    if not raw or not raw.strip():
        return None, None
    parts = [p.strip() for p in re.split(r"[,/|]", raw) if p.strip()]
    if not parts:
        return None, None
    if len(parts) == 1:
        return parts[0], None
    return parts[0], parts[-1]


def is_remote(raw: str | None) -> bool:
    if not raw:
        return False
    folded = fold(raw)
    return any(hint in folded for hint in REMOTE_HINTS)


# --------------------------------------------------------------------------
# Tarih / tecrube hesabi
# --------------------------------------------------------------------------


def parse_date(value: Any) -> date | None:
    """Cok bicimli tarih girdisini date'e cevirir.

    Desteklenen: '2021-03-01', '2021-03', '2021',
    {'year': 2021, 'month': 3}, epoch ms (int).
    """
    if value is None:
        return None

    if isinstance(value, dict):
        year = value.get("year")
        if not year:
            return None
        month = value.get("month") or 1
        day = value.get("day") or 1
        try:
            return date(int(year), int(month), int(day))
        except (ValueError, TypeError):
            return None

    if isinstance(value, (int, float)):
        # 4 haneli sayi yil olarak yorumlanir, digerleri epoch ms.
        number = int(value)
        if 1900 <= number <= 2100:
            return date(number, 1, 1)
        try:
            from datetime import datetime, timezone

            return datetime.fromtimestamp(
                number / 1000, tz=timezone.utc
            ).date()
        except (ValueError, OSError, OverflowError):
            return None

    text = str(value).strip()
    if not text:
        return None
    match = re.match(r"(\d{4})(?:[-/](\d{1,2}))?(?:[-/](\d{1,2}))?", text)
    if not match:
        return None
    year, month, day = match.groups()
    try:
        return date(int(year), int(month or 1), int(day or 1))
    except ValueError:
        return None


def _merge_intervals(
    spans: list[tuple[date, date]]
) -> list[tuple[date, date]]:
    """Cakisan calisma donemlerini birlestirir (ust uste sayilmasin diye)."""
    if not spans:
        return []
    spans = sorted(spans)
    merged = [spans[0]]
    for start, end in spans[1:]:
        last_start, last_end = merged[-1]
        if start <= last_end:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    return merged


def years_from_experience(
    entries: Any, start_paths: list[str], end_paths: list[str]
) -> float | None:
    """Is gecmisi listesinden toplam tecrube yilini hesaplar.

    Cakisan donemler birlestirilir; devam eden isler bugune kadar sayilir.
    """
    from app.sources.mapping import extract  # dairesel import olmasin diye

    if not isinstance(entries, (list, tuple)) or not entries:
        return None

    today = date.today()
    spans: list[tuple[date, date]] = []

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        start = parse_date(extract(entry, start_paths))
        if start is None:
            continue
        end = parse_date(extract(entry, end_paths)) or today
        if end < start:
            start, end = end, start
        spans.append((start, min(end, today)))

    if not spans:
        return None

    total_days = sum(
        (end - start).days for start, end in _merge_intervals(spans)
    )
    years = total_days / 365.25
    return round(years, 1) if years > 0 else None


# --------------------------------------------------------------------------
# Ana donusum
# --------------------------------------------------------------------------


def build_identity_key(
    external_id: str | None, name: str, company: str | None, city: str | None
) -> str:
    """Dedup icin kararli bir kimlik anahtari uretir."""
    if external_id:
        return f"ext:{fold(str(external_id))}"
    seed = "|".join(fold(part or "") for part in (name, company, city))
    return "hash:" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]


def normalize(raw: RawCandidate, mapping: FieldMapping) -> Candidate | None:
    """Ham kaydi Candidate'e cevirir. Isim yoksa kayit atlanir (None doner)."""
    data = raw.payload

    full_name = mapping.get(data, "full_name")
    if not full_name or not str(full_name).strip():
        return None
    full_name = _WS_RE.sub(" ", str(full_name).strip())

    external_id = raw.external_id or mapping.get(data, "external_id")
    external_id = str(external_id) if external_id is not None else None

    location_raw = mapping.get(data, "location_raw")
    location_raw = str(location_raw) if location_raw else None
    city, country = parse_location(location_raw)

    current_company = mapping.get(data, "current_company")
    current_company = (
        _WS_RE.sub(" ", str(current_company).strip())
        if current_company
        else None
    )

    # Tecrube yili: once dogrudan alan, yoksa is gecmisinden hesapla.
    years = mapping.get(data, "years_experience")
    years_value: float | None = None
    if years is not None:
        try:
            years_value = round(float(years), 1)
        except (TypeError, ValueError):
            years_value = None
    if years_value is None:
        years_value = years_from_experience(
            mapping.get(data, "experience_list"),
            mapping.date_fields("start"),
            mapping.date_fields("end"),
        )

    skills: list[str] = []
    seen: set[str] = set()
    for item in mapping.get_list(data, "skills"):
        canonical = canonical_skill(item)
        key = fold(canonical)
        if canonical and key not in seen:
            seen.add(key)
            skills.append(canonical)

    current_title = mapping.get(data, "current_title")
    headline = mapping.get(data, "headline")

    return Candidate(
        external_id=external_id,
        source=raw.source,
        full_name=full_name,
        headline=str(headline).strip() if headline else None,
        current_title=str(current_title).strip() if current_title else None,
        current_company=current_company,
        location_raw=location_raw,
        city=city,
        country=country,
        years_experience=years_value,
        skills=skills,
        languages=mapping.get_list(data, "languages"),
        education=mapping.get_list(data, "education"),
        profile_url=(
            str(mapping.get(data, "profile_url"))
            if mapping.get(data, "profile_url")
            else None
        ),
        identity_key=build_identity_key(
            external_id, full_name, current_company, city
        ),
    )
