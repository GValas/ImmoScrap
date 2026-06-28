"""Tests de deduplication / detection de changement (storage)."""

from __future__ import annotations

from immoscrap.models import Listing, ListingState
from immoscrap.storage.sqlite_store import SqliteStorage
from immoscrap.util.hashing import content_hash


def _listing(price: int = 500000) -> Listing:
    item = Listing(listing_id="L1", price=price, description="desc", rooms=5)
    item.content_hash = content_hash(item)
    return item


def _store():
    s = SqliteStorage(":memory:")
    s.init_db()
    return s


def test_new_then_unchanged():
    s = _store()
    assert s.upsert_listing(_listing()) == ListingState.NEW
    assert s.upsert_listing(_listing()) == ListingState.UNCHANGED


def test_changed_on_price_update():
    s = _store()
    s.upsert_listing(_listing(price=500000))
    assert s.upsert_listing(_listing(price=480000)) == ListingState.CHANGED
    stored = s.get_listing("L1")
    assert stored.price == 480000


def test_notification_dedup_by_hash():
    s = _store()
    item = _listing()
    assert s.already_notified("L1", "p1", item.content_hash) is False
    s.mark_notified("L1", "p1", item.content_hash)
    assert s.already_notified("L1", "p1", item.content_hash) is True
    # Un nouveau content_hash doit pouvoir re-notifier.
    assert s.already_notified("L1", "p1", "autre_hash") is False
