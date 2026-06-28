"""Interface de matching qualitatif."""

from __future__ import annotations

from abc import ABC, abstractmethod

from immoscrap.config import SearchProfile
from immoscrap.models import Listing, MatchResult


class Matcher(ABC):
    @abstractmethod
    def evaluate(self, listing: Listing, profile: SearchProfile) -> MatchResult:
        """Score l'adequation qualitative d'une annonce a un profil."""
