"""Implementation SQLite (SQLModel) de Storage."""

from __future__ import annotations

from pathlib import Path

from sqlmodel import Session, SQLModel, create_engine, select

from immoscrap.models import (
    Listing,
    ListingState,
    MatchResult,
    NotifiedListing,
    RunLog,
    utcnow,
)
from immoscrap.storage.base import Storage


class SqliteStorage(Storage):
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        if str(db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            url = f"sqlite:///{self.db_path}"
        else:
            url = "sqlite://"
        # expire_on_commit=False : les objets restent lisibles apres commit/fermeture
        # de session (le pipeline reutilise l'objet Listing apres l'upsert).
        connect_args = {"check_same_thread": False} if url == "sqlite://" else {}
        self.engine = create_engine(url, echo=False, connect_args=connect_args)

    def _session(self) -> Session:
        return Session(self.engine, expire_on_commit=False)

    def init_db(self) -> None:
        SQLModel.metadata.create_all(self.engine)

    def upsert_listing(self, listing: Listing) -> ListingState:
        with self._session() as session:
            existing = session.get(Listing, listing.listing_id)
            if existing is None:
                session.add(listing)
                session.commit()
                return ListingState.NEW

            if existing.content_hash == listing.content_hash:
                existing.last_seen_at = utcnow()
                session.add(existing)
                session.commit()
                return ListingState.UNCHANGED

            # Contenu modifie : on met a jour les champs en conservant first_seen_at.
            data = listing.model_dump(exclude={"first_seen_at"})
            for key, value in data.items():
                setattr(existing, key, value)
            existing.last_seen_at = utcnow()
            session.add(existing)
            session.commit()
            return ListingState.CHANGED

    def get_listing(self, listing_id: str) -> Listing | None:
        with self._session() as session:
            return session.get(Listing, listing_id)

    def save_match(self, match: MatchResult) -> None:
        with self._session() as session:
            session.add(match)
            session.commit()

    def already_notified(
        self, listing_id: str, profile_id: str, content_hash: str
    ) -> bool:
        with self._session() as session:
            row = session.get(NotifiedListing, (listing_id, profile_id))
            return row is not None and row.content_hash == content_hash

    def mark_notified(
        self, listing_id: str, profile_id: str, content_hash: str
    ) -> None:
        with self._session() as session:
            row = session.get(NotifiedListing, (listing_id, profile_id))
            if row is None:
                row = NotifiedListing(
                    listing_id=listing_id, profile_id=profile_id
                )
            row.content_hash = content_hash
            row.notified_at = utcnow()
            session.add(row)
            session.commit()

    def log_run(self, run: RunLog) -> None:
        with self._session() as session:
            session.add(run)
            session.commit()

    # Utilitaire de lecture (CLI / debug)
    def all_listings(self) -> list[Listing]:
        with self._session() as session:
            return list(session.exec(select(Listing)).all())
