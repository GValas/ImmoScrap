"""Construction des URL de recherche SeLoger a partir d'un SearchProfile.

NOTE specifique-site : le schema d'URL/parametres de SeLoger evolue et utilise des
identifiants de lieu internes ("places"). Ce module isole cette logique afin que tout
le reste du code reste agnostique. Les valeurs ci-dessous sont un point de depart
realiste a CALIBRER contre le site reel en Phase 1.
"""

from __future__ import annotations

from urllib.parse import urlencode

from immoscrap.config import SearchProfile

_BASE = "https://www.seloger.com/list.htm"

# Mapping type de bien -> code SeLoger (1=appartement, 2=maison). A confirmer en live.
_TYPE_CODE = {"appartement": "1", "maison": "2"}


def build_search_urls(profile: SearchProfile, max_pages: int = 2) -> list[str]:
    """Retourne une URL par page de resultats a recuperer pour ce profil."""
    types = ",".join(_TYPE_CODE.get(t.lower(), t) for t in profile.property_types) or "1,2"

    base_params: dict[str, str] = {
        "projects": "2,5",          # 2=achat, 5=vente (cote vendeur). A confirmer.
        "types": types,
        "natures": "1,2,4",         # nature du bien
        "enterprise": "0",
        "qsVersion": "1.0",
    }
    if profile.location:
        # SeLoger attend des "places" encodees ; en l'absence de resolution, on passe
        # les codes/villes en clair (a remplacer par un resolveur de places en Phase 1).
        base_params["places"] = "|".join(profile.location)
    if profile.price_min is not None or profile.price_max is not None:
        lo = profile.price_min if profile.price_min is not None else "NaN"
        hi = profile.price_max if profile.price_max is not None else "NaN"
        base_params["price"] = f"{lo}/{hi}"
    if profile.rooms_min is not None or profile.rooms_max is not None:
        lo = profile.rooms_min if profile.rooms_min is not None else "1"
        hi = profile.rooms_max if profile.rooms_max is not None else "5"
        base_params["rooms"] = ",".join(str(n) for n in range(int(lo), int(hi) + 1))
    if profile.surface_min is not None:
        base_params["surface"] = f"{int(profile.surface_min)}/NaN"

    urls: list[str] = []
    for page in range(1, max_pages + 1):
        params = dict(base_params)
        if page > 1:
            params["LISTING-LISTpg"] = str(page)
        urls.append(f"{_BASE}?{urlencode(params, safe='|,/')}")
    return urls
