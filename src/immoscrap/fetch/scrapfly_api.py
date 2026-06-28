"""Backend de fetch via l'API commerciale ScrapFly (anti-bot externalise).

Alternative au backend auto-heberge : ScrapFly gere DataDome (ASP = Anti Scraping
Protection), le rendu JS et les proxies residentiels. Plus fiable, payant a l'usage.

Necessite la cle SCRAPFLY_API_KEY (env). N'a pas de dependance lourde : on utilise
l'API HTTP directement via httpx (deja transitivement dispo) ou requests.
"""

from __future__ import annotations

from urllib.parse import urlencode

from immoscrap.config import Settings
from immoscrap.fetch.base import (
    AntiBotBlocked,
    FetchError,
    FetchRequest,
    FetchResponse,
    Fetcher,
    looks_like_antibot,
)

_ENDPOINT = "https://api.scrapfly.io/scrape"


class ScrapflyFetcher(Fetcher):
    def __init__(self, settings: Settings) -> None:
        if not settings.scrapfly_api_key:
            raise FetchError("SCRAPFLY_API_KEY manquant pour le backend scrapfly.")
        self.settings = settings

    def fetch(self, req: FetchRequest) -> FetchResponse:
        try:
            import httpx
        except ImportError as exc:  # pragma: no cover
            raise FetchError("httpx requis pour le backend scrapfly.") from exc

        params = {
            "key": self.settings.scrapfly_api_key,
            "url": req.url,
            "asp": "true",                       # bypass anti-bot (DataDome)
            "render_js": "true" if req.render_js else "false",
            "country": self.settings.scrapfly_country,
        }
        api_url = f"{_ENDPOINT}?{urlencode(params)}"
        try:
            resp = httpx.get(api_url, timeout=120)
        except httpx.HTTPError as exc:  # pragma: no cover - reseau
            raise FetchError(f"ScrapFly injoignable : {exc}") from exc

        if resp.status_code != 200:
            raise FetchError(f"ScrapFly status {resp.status_code}: {resp.text[:200]}")

        payload = resp.json().get("result", {})
        html = payload.get("content", "")
        upstream_status = payload.get("status_code", 0)
        if looks_like_antibot(html, upstream_status):
            raise AntiBotBlocked("ScrapFly n'a pas pu passer l'anti-bot")
        return FetchResponse(url=req.url, status=upstream_status or 200, html=html)
