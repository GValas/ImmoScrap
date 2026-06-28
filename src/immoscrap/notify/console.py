"""Notifier console (defaut MVP) : journalise les annonces correspondantes."""

from __future__ import annotations

from immoscrap.config import SearchProfile
from immoscrap.models import Listing, MatchResult
from immoscrap.notify.base import Notifier
from immoscrap.util.logging import get_logger

log = get_logger("immoscrap.notify")


class ConsoleNotifier(Notifier):
    def notify(
        self, listing: Listing, match: MatchResult, profile: SearchProfile
    ) -> None:
        summary = ""
        if isinstance(match.reasons, dict):
            summary = match.reasons.get("summary", "")
        log.info(
            "MATCH [%s] score=%.2f | %s | %s EUR | %s pieces | %s\n  %s\n  %s",
            profile.profile_id,
            match.score,
            listing.title or listing.listing_id,
            listing.price,
            listing.rooms,
            listing.city or "",
            summary,
            listing.url,
        )
