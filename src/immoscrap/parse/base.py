"""Interface de parsing : raw HTML -> objets Listing normalises."""

from __future__ import annotations

from abc import ABC, abstractmethod

from immoscrap.fetch.base import FetchResponse
from immoscrap.models import Listing


class Parser(ABC):
    @abstractmethod
    def parse_search_results(self, resp: FetchResponse) -> list[Listing]:
        """Annonces issues d'une page de resultats de recherche."""

    @abstractmethod
    def parse_detail(self, resp: FetchResponse) -> Listing | None:
        """Annonce enrichie issue d'une page detail (description complete, etc.)."""

    @abstractmethod
    def has_next_page(self, resp: FetchResponse) -> bool:
        """Y a-t-il une page de resultats suivante ?"""
