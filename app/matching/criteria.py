"""Arama kriterleri ve skorlama agirliklari."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class Weights(BaseModel):
    """Kriter agirliklari. Toplami 100 olmak zorunda degil; skor normalize edilir."""

    position: float = 25
    must_have: float = 40
    nice_to_have: float = 15
    experience: float = 12
    location: float = 8

    def total(self) -> float:
        return (
            self.position
            + self.must_have
            + self.nice_to_have
            + self.experience
            + self.location
        )


def _clean_list(values: list[str]) -> list[str]:
    """Bos ve tekrarli girdileri ayiklar, sirayi korur."""
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        item = value.strip()
        if not item:
            continue
        key = item.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


class SearchCriteria(BaseModel):
    position: str = ""
    must_have_skills: list[str] = Field(default_factory=list)
    nice_to_have_skills: list[str] = Field(default_factory=list)

    min_years: float | None = None
    max_years: float | None = None

    locations: list[str] = Field(default_factory=list)
    remote_ok: bool = False

    #: True ise zorunlu skill'lerin TAMAMI yoksa aday elenir.
    #: False ise elenmez, sadece agir puan kaybeder.
    strict: bool = False

    limit: int = 50
    weights: Weights = Field(default_factory=Weights)

    @field_validator("must_have_skills", "nice_to_have_skills", "locations")
    @classmethod
    def _dedupe(cls, v: list[str]) -> list[str]:
        return _clean_list(v)

    @field_validator("position")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    def model_post_init(self, __context) -> None:
        if (
            self.min_years is not None
            and self.max_years is not None
            and self.min_years > self.max_years
        ):
            # Kullaniciyi hata ile durdurmak yerine sessizce duzelt.
            object.__setattr__(self, "min_years", self.max_years)
