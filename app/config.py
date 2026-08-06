"""Uygulama ayarlari.

Bagli bir veri saglayicisi olmadigi icin burada hicbir API anahtari yoktur.
Kaynak secimi ve dosya yollari disinda ayar tutulmaz.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    candidate_source: str = "file"
    source_file: Path = Path("data/candidates.json")
    mapping_file: Path = Path("config/mapping.yaml")

    # Sonuclar yalnizca bellekte tutulur; bu sure dolunca silinir.
    result_ttl_seconds: int = 1800

    def resolve(self, path: Path) -> Path:
        """Goreli yollari proje kokune gore mutlaklastirir."""
        return path if path.is_absolute() else PROJECT_ROOT / path


settings = Settings()
