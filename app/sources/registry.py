"""Kaynak secimi.

Yeni bir kaynak yazildiginda buraya tek satir eklenir; motorda hicbir sey
degismez. Su an kayitli tek kaynak dosya tabanli notr giris noktasidir.

Ileride eklenebilecekler (bkz. RAPOR.md — hicbiri bu repoda YOKTUR):
    "recruiter_export" -> LinkedIn Recruiter disa aktarimi
    "rsc"              -> Recruiter System Connect (resmi partner API'si)
    "consent"          -> Aday onayli (Sign In with LinkedIn) akis
    "<saglayici>"      -> Lisansli ucuncu parti veri saglayicisi
"""

from __future__ import annotations

from app.config import settings
from app.sources.base import CandidateSource, SourceNotConfigured
from app.sources.file_source import FileSource

#: Kayitli kaynak yapicilari.
_BUILDERS: dict[str, callable] = {
    "file": lambda: FileSource(settings.resolve(settings.source_file)),
}


def available_sources() -> list[str]:
    return sorted(_BUILDERS)


def get_source(name: str | None = None) -> CandidateSource:
    key = (name or settings.candidate_source).strip().lower()
    builder = _BUILDERS.get(key)
    if builder is None:
        raise SourceNotConfigured(
            f"Bilinmeyen kaynak: '{key}'. "
            f"Kayıtlı kaynaklar: {', '.join(available_sources())}"
        )
    return builder()
