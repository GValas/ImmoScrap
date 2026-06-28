"""Parser specifique SeLoger : extraction du JSON embarque (__NEXT_DATA__).

SeLoger est une application Next.js : les donnees des annonces sont presentes dans
un script <script id="__NEXT_DATA__" type="application/json">...</script>. Parser ce
JSON est bien plus stable que du scraping CSS.

AVERTISSEMENT : la forme exacte du JSON SeLoger evolue et doit etre CALIBREE contre
le site reel (Phase 1). Pour rester robuste aux changements de nesting, on recherche
recursivement les objets ressemblant a une annonce (id + prix), plutot que de coder
un chemin rigide. La fixture de test reproduit une forme plausible de ce JSON.
"""

from __future__ import annotations

import json
import re
from typing import Any

from bs4 import BeautifulSoup

from immoscrap.fetch.base import FetchResponse
from immoscrap.models import Listing
from immoscrap.parse.base import Parser
from immoscrap.util.hashing import content_hash
from immoscrap.util.logging import get_logger

log = get_logger(__name__)

# Cles candidates par champ : on prend la premiere presente (tolerance aux renommages).
_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "listing_id": ("id", "listingId", "idAnnonce", "reference"),
    "url": ("url", "permalink", "classifiedURL", "link"),
    "title": ("title", "titre", "publicationTitle"),
    "description": ("description", "descriptif", "text"),
    "price": ("price", "prix", "pricing"),
    "property_type": ("propertyType", "type", "estateType", "nature"),
    "rooms": ("rooms", "roomCount", "nbRooms", "pieces"),
    "bedrooms": ("bedrooms", "bedroomCount", "nbBedrooms", "chambres"),
    "surface_m2": ("surface", "livingArea", "area", "surfaceArea"),
    "postal_code": ("postalCode", "zipCode", "cp"),
    "city": ("city", "ville", "cityLabel"),
    "latitude": ("latitude", "lat"),
    "longitude": ("longitude", "lng", "lon"),
}


class SeLogerParser(Parser):
    def parse_search_results(self, resp: FetchResponse) -> list[Listing]:
        data = self._extract_next_data(resp.html)
        if data is None:
            return []
        raw_listings = _find_listing_dicts(data)
        out: list[Listing] = []
        for raw in raw_listings:
            listing = self._to_listing(raw)
            if listing is not None:
                out.append(listing)
        log.info("parse: %d annonces extraites", len(out))
        return out

    def parse_detail(self, resp: FetchResponse) -> Listing | None:
        results = self.parse_search_results(resp)
        return results[0] if results else None

    def has_next_page(self, resp: FetchResponse) -> bool:
        data = self._extract_next_data(resp.html) or {}
        paging = _find_paging_dict(data)
        if isinstance(paging, dict):
            cur = paging.get("current") or paging.get("page")
            total = paging.get("totalPages") or paging.get("pageCount")
            if isinstance(cur, int) and isinstance(total, int):
                return cur < total
        return False

    # --- internes ---------------------------------------------------------

    @staticmethod
    def _extract_next_data(html: str) -> dict | None:
        soup = BeautifulSoup(html, "html.parser")
        tag = soup.find("script", id="__NEXT_DATA__")
        if tag and tag.string:
            try:
                return json.loads(tag.string)
            except json.JSONDecodeError:
                log.warning("__NEXT_DATA__ illisible (JSON invalide)")
                return None
        # Fallback : recherche d'un blob JSON inline.
        m = re.search(r'id="__NEXT_DATA__"[^>]*>(\{.*?\})</script>', html, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except json.JSONDecodeError:
                return None
        return None

    def _to_listing(self, raw: dict[str, Any]) -> Listing | None:
        get = lambda field: _first_value(raw, _FIELD_ALIASES[field])  # noqa: E731

        listing_id = get("listing_id")
        if listing_id is None:
            return None

        price = _coerce_int(_unwrap_price(get("price")))
        photos = _extract_photos(raw)

        listing = Listing(
            listing_id=str(listing_id),
            source="seloger",
            url=str(get("url") or ""),
            title=_coerce_str(get("title")),
            description=_coerce_str(get("description")),
            price=price,
            property_type=_coerce_str(get("property_type")),
            rooms=_coerce_int(get("rooms")),
            bedrooms=_coerce_int(get("bedrooms")),
            surface_m2=_coerce_float(get("surface_m2")),
            postal_code=_coerce_str(get("postal_code")),
            city=_coerce_str(get("city")),
            latitude=_coerce_float(get("latitude")),
            longitude=_coerce_float(get("longitude")),
            photo_urls=photos,
            features=_extract_features(raw),
            raw_json=raw,
        )
        listing.location_raw = " ".join(
            x for x in (listing.postal_code, listing.city) if x
        ) or None
        listing.content_hash = content_hash(listing)
        return listing


# --- helpers de navigation/coercition ------------------------------------


def _first_value(d: dict, keys: tuple[str, ...]) -> Any:
    for k in keys:
        if isinstance(d, dict) and k in d and d[k] not in (None, ""):
            return d[k]
    return None


def _unwrap_price(value: Any) -> Any:
    """Le prix peut etre un nombre ou un objet {'value': ...} / {'amount': ...}."""
    if isinstance(value, dict):
        return value.get("value") or value.get("amount") or value.get("price")
    return value


def _looks_like_listing(d: dict) -> bool:
    has_id = any(k in d for k in _FIELD_ALIASES["listing_id"])
    has_price = any(k in d for k in _FIELD_ALIASES["price"])
    has_type = any(k in d for k in _FIELD_ALIASES["property_type"])
    return has_id and (has_price or has_type)


def _find_listing_dicts(node: Any, _depth: int = 0) -> list[dict]:
    """Parcourt recursivement la structure et collecte les dicts d'annonce."""
    found: list[dict] = []
    if _depth > 30:
        return found
    if isinstance(node, dict):
        if _looks_like_listing(node):
            found.append(node)
        else:
            for v in node.values():
                found.extend(_find_listing_dicts(v, _depth + 1))
    elif isinstance(node, list):
        for v in node:
            found.extend(_find_listing_dicts(v, _depth + 1))
    return found


def _find_paging_dict(node: Any, _depth: int = 0) -> dict | None:
    """Recherche recursive d'un objet de pagination (current/totalPages)."""
    if _depth > 30:
        return None
    if isinstance(node, dict):
        keys = set(node.keys())
        if keys & {"current", "page"} and keys & {"totalPages", "pageCount"}:
            return node
        for v in node.values():
            found = _find_paging_dict(v, _depth + 1)
            if found is not None:
                return found
    elif isinstance(node, list):
        for v in node:
            found = _find_paging_dict(v, _depth + 1)
            if found is not None:
                return found
    return None


def _extract_photos(raw: dict) -> list[str]:
    for key in ("photos", "pictures", "images", "media"):
        val = raw.get(key)
        if isinstance(val, list):
            urls = []
            for item in val:
                if isinstance(item, str):
                    urls.append(item)
                elif isinstance(item, dict):
                    u = item.get("url") or item.get("href") or item.get("src")
                    if u:
                        urls.append(u)
            if urls:
                return urls
    return []


def _extract_features(raw: dict) -> dict:
    out: dict[str, Any] = {}
    for key in ("features", "options", "energyClass", "ges", "floor", "garden"):
        if key in raw:
            out[key] = raw[key]
    return out


def _coerce_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(float(str(value).replace(" ", "").replace(" ", "")))
    except (ValueError, TypeError):
        return None


def _coerce_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(str(value).replace(",", ".").replace(" ", ""))
    except (ValueError, TypeError):
        return None


def _coerce_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value).strip() or None
