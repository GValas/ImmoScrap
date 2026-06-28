"""Test d'integration du pipeline complet, hors-ligne (FakeFetcher + matcher simule)."""

from __future__ import annotations

from immoscrap.config import SearchProfile, Settings
from immoscrap.fetch.fake import FakeFetcher
from immoscrap.match.base import Matcher
from immoscrap.models import Listing, MatchResult
from immoscrap.parse.seloger import SeLogerParser
from immoscrap.pipeline import Pipeline
from immoscrap.storage.sqlite_store import SqliteStorage


class AlwaysMatch(Matcher):
    def evaluate(self, listing: Listing, profile: SearchProfile) -> MatchResult:
        return MatchResult(
            listing_id=listing.listing_id, profile_id=profile.profile_id,
            score=1.0, passed=True, reasons={"summary": "ok"},
            content_hash=listing.content_hash,
        )


def _profile() -> SearchProfile:
    return SearchProfile(
        profile_id="lyon", property_types=["maison"], location=["69"],
        price_min=300000, price_max=650000, rooms_min=4, surface_min=90,
        criteria=["calme"], notify_channels=["console"],
    )


def _pipeline():
    settings = Settings(fetch_backend="fake", max_pages_per_search=1, default_notify_channels=["console"])
    storage = SqliteStorage(":memory:")
    storage.init_db()
    pipe = Pipeline(settings, FakeFetcher(), SeLogerParser(), storage, AlwaysMatch())
    return pipe, storage


def test_end_to_end_first_run_filters_dedups_matches():
    pipe, _ = _pipeline()
    (run,) = pipe.run([_profile()])
    # 3 annonces, 1 appartement filtre -> 2 maisons nouvelles, 2 matchs, 2 notifs.
    assert run.fetched == 3
    assert run.filtered == 1
    assert run.new == 2
    assert run.matched == 2
    assert run.notified == 2
    assert run.blocked is False


def test_second_run_is_all_unchanged_no_llm_no_notify():
    pipe, _ = _pipeline()
    profile = _profile()
    pipe.run([profile])
    (run2,) = pipe.run([profile])
    assert run2.new == 0
    assert run2.changed == 0
    assert run2.matched == 0
    assert run2.notified == 0
