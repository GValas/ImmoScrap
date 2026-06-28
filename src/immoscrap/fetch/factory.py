"""Selection du backend de fetch selon la configuration."""

from __future__ import annotations

from immoscrap.config import Settings
from immoscrap.fetch.base import Fetcher


def make_fetcher(settings: Settings) -> Fetcher:
    backend = (settings.fetch_backend or "fake").lower()
    if backend == "fake":
        from immoscrap.fetch.fake import FakeFetcher

        return FakeFetcher()
    if backend == "playwright":
        from immoscrap.fetch.playwright_stealth import PlaywrightFetcher

        return PlaywrightFetcher(settings)
    if backend == "scrapfly":
        # Backend commercial laisse branchable (non implemente par defaut).
        raise NotImplementedError(
            "Backend 'scrapfly' non implemente. Voir fetch/factory.py pour l'ajouter."
        )
    raise ValueError(f"fetch_backend inconnu : {backend!r}")
