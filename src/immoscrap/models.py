"""Modeles de donnees persistes (SQLModel / SQLite).

Le contrat de deduplication repose sur `Listing.listing_id` (cle primaire stable
issue de SeLoger) + `Listing.content_hash` (detection de changement). C'est ce qui
permet de ne lancer le LLM que sur les annonces NOUVELLES ou MODIFIEES.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from sqlalchemy import Column
from sqlalchemy.types import JSON
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ListingState(str, Enum):
    """Resultat d'un upsert : pilote le declenchement du LLM."""

    NEW = "new"
    CHANGED = "changed"
    UNCHANGED = "unchanged"


class Listing(SQLModel, table=True):
    """Une annonce immobiliere normalisee (independante du HTML source)."""

    listing_id: str = Field(primary_key=True)
    source: str = "seloger"
    url: str = ""
    title: str | None = None
    description: str | None = None  # entree principale du LLM

    price: int | None = None
    currency: str = "EUR"
    property_type: str | None = None  # maison / appartement / ...
    rooms: int | None = None          # "pieces"
    bedrooms: int | None = None
    surface_m2: float | None = None

    location_raw: str | None = None
    postal_code: str | None = None
    city: str | None = None
    latitude: float | None = None
    longitude: float | None = None

    photo_urls: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    features: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))

    content_hash: str = ""
    first_seen_at: datetime = Field(default_factory=utcnow)
    last_seen_at: datetime = Field(default_factory=utcnow)
    raw_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))


class MatchResult(SQLModel, table=True):
    """Verdict du LLM pour une (annonce, profil) a un content_hash donne."""

    id: int | None = Field(default=None, primary_key=True)
    listing_id: str = Field(index=True)
    profile_id: str = Field(index=True)
    score: float = 0.0
    passed: bool = False
    reasons: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    model: str = ""
    content_hash: str = ""  # version de l'annonce qui a ete jugee
    evaluated_at: datetime = Field(default_factory=utcnow)


class NotifiedListing(SQLModel, table=True):
    """Trace des notifications deja envoyees (dedup des alertes)."""

    listing_id: str = Field(primary_key=True)
    profile_id: str = Field(primary_key=True)
    content_hash: str = ""
    notified_at: datetime = Field(default_factory=utcnow)


class RunLog(SQLModel, table=True):
    """Journal d'un run (par profil) : observabilite et debug."""

    id: int | None = Field(default=None, primary_key=True)
    profile_id: str = Field(index=True)
    started_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None
    fetched: int = 0
    filtered: int = 0
    new: int = 0
    changed: int = 0
    matched: int = 0
    notified: int = 0
    blocked: bool = False  # challenge DataDome rencontre
    errors: list[str] = Field(default_factory=list, sa_column=Column(JSON))
