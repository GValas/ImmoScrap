"""Notifier email (SMTP). Active si les variables SMTP sont renseignees (.env)."""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage

from immoscrap.config import SearchProfile
from immoscrap.models import Listing, MatchResult
from immoscrap.notify.base import Notifier
from immoscrap.util.logging import get_logger

log = get_logger("immoscrap.notify")


class EmailNotifier(Notifier):
    def __init__(self) -> None:
        self.host = os.environ.get("IMMOSCRAP_SMTP_HOST")
        self.port = int(os.environ.get("IMMOSCRAP_SMTP_PORT", "587"))
        self.user = os.environ.get("IMMOSCRAP_SMTP_USER")
        self.password = os.environ.get("IMMOSCRAP_SMTP_PASSWORD")
        self.sender = os.environ.get("IMMOSCRAP_SMTP_FROM", self.user or "")
        self.recipient = os.environ.get("IMMOSCRAP_SMTP_TO", "")

    def notify(
        self, listing: Listing, match: MatchResult, profile: SearchProfile
    ) -> None:
        if not (self.host and self.recipient):
            log.warning("EmailNotifier non configure (SMTP_HOST/SMTP_TO manquants)")
            return
        msg = EmailMessage()
        msg["Subject"] = f"[ImmoScrap] {profile.name} : {listing.title or listing.listing_id}"
        msg["From"] = self.sender
        msg["To"] = self.recipient
        summary = match.reasons.get("summary", "") if isinstance(match.reasons, dict) else ""
        msg.set_content(
            f"Score: {match.score}\n"
            f"Prix: {listing.price} EUR | Pieces: {listing.rooms} | "
            f"Surface: {listing.surface_m2} m2 | Ville: {listing.city}\n"
            f"{summary}\n\n{listing.url}\n"
        )
        with smtplib.SMTP(self.host, self.port) as server:
            server.starttls()
            if self.user and self.password:
                server.login(self.user, self.password)
            server.send_message(msg)
        log.info("Email envoye pour %s", listing.listing_id)
