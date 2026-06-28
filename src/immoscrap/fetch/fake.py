"""Backend de fetch hors-ligne : sert une fixture HTML sauvegardee.

Permet de developper et tester tout le pipeline (parse -> dedup -> LLM -> notif)
sans toucher au site reel : rapide, deterministe et sans risque juridique.
"""

from __future__ import annotations

from pathlib import Path

from immoscrap.fetch.base import FetchRequest, FetchResponse, Fetcher

_DEFAULT_FIXTURE = (
    Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "seloger_search.html"
)


class FakeFetcher(Fetcher):
    def __init__(self, fixture_path: str | Path | None = None) -> None:
        self.fixture_path = Path(fixture_path) if fixture_path else _DEFAULT_FIXTURE

    def fetch(self, req: FetchRequest) -> FetchResponse:
        html = self.fixture_path.read_text(encoding="utf-8")
        return FetchResponse(url=req.url, status=200, html=html, from_cache=True)
