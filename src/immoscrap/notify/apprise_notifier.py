"""Notifier multi-canaux via apprise (Telegram, Discord, Slack, etc.).

Les destinations sont fournies par IMMOSCRAP_APPRISE_URLS (liste separee par des
virgules), au format apprise (ex. "tgram://bottoken/chatid", "discord://...").

Dependance optionnelle : pip install -e ".[notify]"
"""

from __future__ import annotations

import os

from immoscrap.config import SearchProfile
from immoscrap.models import Listing, MatchResult
from immoscrap.notify.base import Notifier
from immoscrap.util.logging import get_logger

log = get_logger("immoscrap.notify")


class AppriseNotifier(Notifier):
    def __init__(self, urls: list[str] | None = None) -> None:
        if urls is None:
            raw = os.environ.get("IMMOSCRAP_APPRISE_URLS", "")
            urls = [u.strip() for u in raw.split(",") if u.strip()]
        self.urls = urls

    def notify(
        self, listing: Listing, match: MatchResult, profile: SearchProfile
    ) -> None:
        if not self.urls:
            log.warning("AppriseNotifier sans destination (IMMOSCRAP_APPRISE_URLS vide)")
            return
        try:
            import apprise
        except ImportError:  # pragma: no cover
            log.error("apprise non installe. Faire : pip install -e '.[notify]'")
            return
        ap = apprise.Apprise()
        for url in self.urls:
            ap.add(url)
        summary = match.reasons.get("summary", "") if isinstance(match.reasons, dict) else ""
        ap.notify(
            title=f"[ImmoScrap] {profile.name}",
            body=(
                f"{listing.title or listing.listing_id}\n"
                f"{listing.price} EUR | {listing.rooms}p | {listing.city or ''}\n"
                f"score={match.score} | {summary}\n{listing.url}"
            ),
        )
        log.info("Notification apprise envoyee pour %s", listing.listing_id)
