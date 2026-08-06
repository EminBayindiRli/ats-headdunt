"""Veri kaynagi arayuzu (port).

Bu dosya projenin kasitli olarak BOS BIRAKILAN baglanti noktasidir.
Motor tarafi (normalize -> dedup -> skorlama -> ekran) tamamen hazirdir;
aday verisinin nereden gelecegi bir is/hukuk kararidir ve bu repoda
hicbir saglayiciya baglanti kurulmaz. Ayrintili gerekce icin RAPOR.md.

Yeni bir kaynak eklemek icin `CandidateSource`'u implemente etmek yeterlidir;
motorda tek satir degismez.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import AsyncIterator

from pydantic import BaseModel

from app.matching.criteria import SearchCriteria
from app.models import RawCandidate


class SourceNotConfigured(RuntimeError):
    """Kaynak kullanilabilir durumda degil (dosya yok, anahtar yok vb.)."""


class SourceCapabilities(BaseModel):
    """Kaynagin neyi kendi tarafinda yapabildigi.

    Kaynak bir kriteri sunucu tarafinda filtreleyebiliyorsa motor ayni
    filtreyi tekrar uygulamaz; yapamiyorsa motor yerelde filtreler.
    """

    name: str
    #: Kaynagin sunucu tarafinda filtreleyebildigi kriter adlari.
    server_side_filters: set[str] = set()
    #: Kaynak tek seferde en fazla kac kayit dondurebilir (None = sinirsiz).
    max_results: int | None = None
    #: Kisa, insan okunur aciklama — UI'da kaynak rozetinde gosterilir.
    description: str = ""


class CandidateSource(ABC):
    """Aday verisi ureten her kaynagin uymasi gereken sozlesme."""

    @property
    @abstractmethod
    def capabilities(self) -> SourceCapabilities: ...

    @abstractmethod
    async def search(
        self, criteria: SearchCriteria
    ) -> AsyncIterator[RawCandidate]:
        """Kriterlere uyan ham adaylari akis halinde uretir.

        Uygulayanlar icin notlar:
          * Sonuclari biriktirmeden `yield` edin; motor akisi tuketir.
          * Kaynak calistirilamiyorsa `SourceNotConfigured` firlatin.
          * Donen sozluk ham birakilmalidir; alan eslemesi
            `config/mapping.yaml` uzerinden yapilir.
        """
        raise NotImplementedError
        yield  # pragma: no cover  (bu satir metodu async generator yapar)

    async def health(self) -> tuple[bool, str]:
        """Kaynagin kullanilabilir olup olmadigini soyler. UI'da gosterilir."""
        return True, "hazir"
