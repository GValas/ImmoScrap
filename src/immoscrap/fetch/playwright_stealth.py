"""Backend de fetch auto-heberge : navigateur furtif (Playwright + stealth).

C'est le backend retenu pour le MVP. Il reste FRAGILE face a DataDome : sans proxy
residentiel/mobile et sans calibrage du timing, il sera bloque rapidement.

Dependances optionnelles (importees paresseusement) :
    pip install -e ".[playwright]"  &&  playwright install chromium
"""

from __future__ import annotations

from immoscrap.config import Settings
from immoscrap.fetch.base import (
    AntiBotBlocked,
    FetchError,
    FetchRequest,
    FetchResponse,
    Fetcher,
    looks_like_antibot,
)
from immoscrap.util.logging import get_logger

log = get_logger(__name__)


class PlaywrightFetcher(Fetcher):
    """Recupere les pages via un Chromium furtif, avec proxy optionnel."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._pw = None
        self._browser = None
        self._context = None

    def _ensure_browser(self) -> None:
        if self._browser is not None:
            return
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:  # pragma: no cover - depend de l'install
            raise FetchError(
                "playwright non installe. Faire : pip install -e '.[playwright]' "
                "&& playwright install chromium"
            ) from exc

        self._pw = sync_playwright().start()
        launch_kwargs: dict = {
            "headless": True,
            # Args qui reduisent un peu la detectabilite headless.
            "args": ["--disable-blink-features=AutomationControlled"],
        }
        if self.settings.browser_executable_path:
            launch_kwargs["executable_path"] = self.settings.browser_executable_path
        if self.settings.proxy_url:
            launch_kwargs["proxy"] = {"server": self.settings.proxy_url}
        self._browser = self._pw.chromium.launch(**launch_kwargs)
        self._context = self._browser.new_context(
            locale="fr-FR",
            timezone_id="Europe/Paris",
            viewport={"width": 1366, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
        )

    def fetch(self, req: FetchRequest) -> FetchResponse:
        self._ensure_browser()
        assert self._context is not None
        page = self._context.new_page()
        try:
            try:
                from playwright_stealth import stealth_sync

                stealth_sync(page)
            except ImportError:  # pragma: no cover
                log.warning("playwright-stealth absent : detection anti-bot plus probable")

            if req.extra_headers:
                page.set_extra_http_headers(req.extra_headers)

            resp = page.goto(req.url, wait_until="domcontentloaded", timeout=45000)
            status = resp.status if resp else 0

            self._humanize(page)

            html = page.content()
            if looks_like_antibot(html, status):
                raise AntiBotBlocked(f"Challenge anti-bot detecte (status={status})")
            return FetchResponse(url=req.url, status=status, html=html)
        finally:
            page.close()

    @staticmethod
    def _humanize(page) -> None:  # pragma: no cover - depend du navigateur
        """Mouvements/scroll/pauses pour imiter un humain (signaux DataDome)."""
        import random

        try:
            page.wait_for_timeout(random.randint(800, 2000))
            for _ in range(random.randint(2, 4)):
                page.mouse.move(random.randint(0, 1200), random.randint(0, 800))
                page.mouse.wheel(0, random.randint(400, 1200))
                page.wait_for_timeout(random.randint(400, 1200))
            # Laisse le temps au JS (Next.js) d'hydrater le __NEXT_DATA__.
            page.wait_for_timeout(random.randint(500, 1500))
        except Exception:
            pass

    def close(self) -> None:  # pragma: no cover - cycle de vie navigateur
        if self._context:
            self._context.close()
        if self._browser:
            self._browser.close()
        if self._pw:
            self._pw.stop()
        self._context = self._browser = self._pw = None
