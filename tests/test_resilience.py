"""Tests de resilience du pipeline : retries reseau vs challenge anti-bot."""

from __future__ import annotations

import pytest

from immoscrap.config import Settings
from immoscrap.fetch.base import (
    AntiBotBlocked,
    FetchError,
    FetchRequest,
    FetchResponse,
    Fetcher,
)
from immoscrap.parse.seloger import SeLogerParser
from immoscrap.pipeline import Pipeline
from immoscrap.storage.sqlite_store import SqliteStorage


class FlakyFetcher(Fetcher):
    """Echoue `fails` fois (FetchError) puis renvoie une page vide valide."""

    def __init__(self, fails: int) -> None:
        self.fails = fails
        self.calls = 0

    def fetch(self, req: FetchRequest) -> FetchResponse:
        self.calls += 1
        if self.calls <= self.fails:
            raise FetchError("erreur reseau transitoire")
        return FetchResponse(url=req.url, status=200, html="<html></html>")


class BlockedFetcher(Fetcher):
    def __init__(self) -> None:
        self.calls = 0

    def fetch(self, req: FetchRequest) -> FetchResponse:
        self.calls += 1
        raise AntiBotBlocked("datadome")


def _pipeline(fetcher: Fetcher, retries: int = 2):
    settings = Settings(
        fetch_backend="fake", max_pages_per_search=1,
        fetch_retries=retries, fetch_backoff_base=0.0,  # pas d'attente en test
    )
    storage = SqliteStorage(":memory:")
    storage.init_db()
    return Pipeline(settings, fetcher, SeLogerParser(), storage, None)


def test_transient_error_is_retried(monkeypatch):
    # neutralise l'attente exponentielle
    import tenacity
    monkeypatch.setattr(tenacity.nap, "sleep", lambda *_: None)
    fetcher = FlakyFetcher(fails=2)
    pipe = _pipeline(fetcher, retries=2)
    (run,) = pipe.run([_min_profile()])
    assert fetcher.calls == 3  # 2 echecs + 1 succes
    assert run.blocked is False


def test_antibot_is_not_retried_and_flags_run():
    fetcher = BlockedFetcher()
    pipe = _pipeline(fetcher, retries=5)
    (run,) = pipe.run([_min_profile()])
    assert fetcher.calls == 1  # pas de retry sur anti-bot
    assert run.blocked is True


def _min_profile():
    from immoscrap.config import SearchProfile

    return SearchProfile(profile_id="p", property_types=["maison"])


if __name__ == "__main__":  # pragma: no cover
    pytest.main([__file__])
