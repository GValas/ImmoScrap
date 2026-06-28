"""Interface de persistance."""

from __future__ import annotations

from abc import ABC, abstractmethod

from immoscrap.models import Listing, ListingState, MatchResult, RunLog


class Storage(ABC):
    @abstractmethod
    def init_db(self) -> None: ...

    @abstractmethod
    def upsert_listing(self, listing: Listing) -> ListingState:
        """Insere/maj une annonce et renvoie NEW / CHANGED / UNCHANGED."""

    @abstractmethod
    def get_listing(self, listing_id: str) -> Listing | None: ...

    @abstractmethod
    def save_match(self, match: MatchResult) -> None: ...

    @abstractmethod
    def already_notified(self, listing_id: str, profile_id: str, content_hash: str) -> bool:
        """Vrai si cette version (content_hash) de l'annonce a deja ete notifiee."""

    @abstractmethod
    def mark_notified(self, listing_id: str, profile_id: str, content_hash: str) -> None: ...

    @abstractmethod
    def log_run(self, run: RunLog) -> None: ...
