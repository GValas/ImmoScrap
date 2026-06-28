"""Interface de notification."""

from __future__ import annotations

from abc import ABC, abstractmethod

from immoscrap.config import SearchProfile
from immoscrap.models import Listing, MatchResult


class Notifier(ABC):
    @abstractmethod
    def notify(
        self, listing: Listing, match: MatchResult, profile: SearchProfile
    ) -> None: ...
