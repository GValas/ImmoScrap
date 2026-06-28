"""Chargement et validation de la configuration.

- `Settings` : config globale (env via pydantic-settings + override depuis settings.yaml).
- `SearchProfile` : un profil de recherche (filtres structures + criteres qualitatifs),
  charge depuis searches.yaml. Ce n'est PAS une table : les profils vivent en config.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Config globale. Les secrets viennent de l'environnement (prefixe IMMOSCRAP_)."""

    model_config = SettingsConfigDict(
        env_prefix="IMMOSCRAP_", env_file=".env", extra="ignore"
    )

    fetch_backend: str = "fake"
    db_path: str = "data/immoscrap.db"
    searches_path: str = "config/searches.yaml"

    # Backend Playwright (Phase 1)
    proxy_url: str | None = None

    # Ollama (Phase 2)
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"

    # Politesse / anti-bot
    max_pages_per_search: int = 2
    fetch_detail_pages: bool = False
    min_delay_seconds: float = 3.0
    max_delay_seconds: float = 8.0

    default_notify_channels: list[str] = Field(default_factory=lambda: ["console"])

    # Backend commercial optionnel
    scrapfly_api_key: str | None = None

    @classmethod
    def load(cls, settings_yaml: str | Path = "config/settings.yaml") -> "Settings":
        """Charge le YAML puis applique les overrides d'environnement (env > yaml)."""
        data: dict = {}
        path = Path(settings_yaml)
        if path.exists():
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        # pydantic-settings : l'environnement prime grace a _env_file/env_prefix.
        return cls(**data)


class SearchProfile(BaseModel):
    """Filtres structures + criteres qualitatifs d'une recherche enregistree."""

    profile_id: str
    name: str = ""
    enabled: bool = True

    # Filtres structures
    location: list[str] = Field(default_factory=list)
    property_types: list[str] = Field(default_factory=list)
    price_min: int | None = None
    price_max: int | None = None
    rooms_min: int | None = None
    rooms_max: int | None = None
    surface_min: float | None = None

    # Qualitatif (LLM)
    wishes: str = ""
    criteria: list[str] = Field(default_factory=list)
    must_have: list[str] = Field(default_factory=list)
    match_threshold: float = 0.6
    use_vision: bool = False

    notify_channels: list[str] = Field(default_factory=list)

    def effective_criteria(self) -> list[str]:
        """Criteres a evaluer : la liste explicite, sinon derivee du texte libre."""
        if self.criteria:
            return self.criteria
        # Fallback simpliste : une phrase = un critere. Un decoupage LLM serait mieux.
        return [c.strip() for c in self.wishes.replace("\n", " ").split(",") if c.strip()]


def load_search_profiles(path: str | Path) -> list[SearchProfile]:
    """Charge la liste des profils depuis searches.yaml."""
    p = Path(path)
    if not p.exists():
        return []
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return [SearchProfile(**item) for item in raw.get("profiles", [])]
