"""Filtrage structure local (gratuit) : retire les annonces hors criteres avant le LLM."""

from __future__ import annotations

from immoscrap.config import SearchProfile
from immoscrap.models import Listing


def passes_structured_filter(listing: Listing, profile: SearchProfile) -> bool:
    """Verifie prix / pieces / surface / type / localisation contre le profil."""
    if profile.price_min is not None and (listing.price or 0) < profile.price_min:
        return False
    if profile.price_max is not None and listing.price is not None and listing.price > profile.price_max:
        return False
    if profile.rooms_min is not None and (listing.rooms or 0) < profile.rooms_min:
        return False
    if profile.rooms_max is not None and listing.rooms is not None and listing.rooms > profile.rooms_max:
        return False
    if profile.surface_min is not None and (listing.surface_m2 or 0) < profile.surface_min:
        return False
    if profile.property_types:
        ptype = (listing.property_type or "").lower()
        if ptype and not any(t.lower() in ptype for t in profile.property_types):
            return False
    if profile.location:
        loc = " ".join(x for x in (listing.postal_code, listing.city) if x).lower()
        if loc and not any(str(p).lower() in loc for p in profile.location):
            return False
    return True
