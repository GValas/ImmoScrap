"""Calcul du hash de contenu d'une annonce (detection de changement)."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from immoscrap.models import Listing

# Champs qui, s'ils changent, justifient une re-evaluation LLM / une re-notification.
_HASH_FIELDS = ("price", "description", "rooms", "bedrooms", "surface_m2", "photo_urls")


def content_hash(listing: "Listing") -> str:
    payload = {f: getattr(listing, f, None) for f in _HASH_FIELDS}
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()
