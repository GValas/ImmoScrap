"""Interface de recuperation (fetch) + exceptions.

C'est le point de bascule entre backends (fake / playwright / scrapfly). Tout le
reste du pipeline ne depend QUE de cette interface, jamais d'une implementation
concrete : c'est le coeur de la resilience face a l'anti-bot.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class FetchRequest:
    url: str
    render_js: bool = True
    extra_headers: dict[str, str] = field(default_factory=dict)


@dataclass
class FetchResponse:
    url: str
    status: int
    html: str
    from_cache: bool = False


class FetchError(Exception):
    """Echec generique de recuperation."""


class AntiBotBlocked(FetchError):
    """Challenge anti-bot (DataDome) detecte : signal pour passer en mode degrade."""


class Fetcher(ABC):
    @abstractmethod
    def fetch(self, req: FetchRequest) -> FetchResponse: ...

    def close(self) -> None:  # pragma: no cover - optionnel selon backend
        """Liberation des ressources (navigateur, session). Surchargeable."""


# Marqueurs textuels typiques d'une page de challenge DataDome.
_DATADOME_MARKERS = (
    "datadome",
    "geo.captcha-delivery.com",
    "interstitial",
    "captcha-delivery",
)


def looks_like_antibot(html: str, status: int) -> bool:
    """Heuristique : la reponse est-elle une page de challenge plutot que du contenu ?"""
    if status in (403, 405, 429):
        return True
    low = html.lower()
    return any(marker in low for marker in _DATADOME_MARKERS)
