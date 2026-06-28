"""Construction du prompt d'evaluation qualitative et du schema de sortie."""

from __future__ import annotations

import json

from immoscrap.config import SearchProfile
from immoscrap.models import Listing

SYSTEM_PROMPT = (
    "Tu es un assistant immobilier. Tu juges si une annonce correspond aux souhaits "
    "d'un acheteur, en t'appuyant UNIQUEMENT sur le texte fourni. N'invente aucun fait. "
    "Si le texte ne dit rien sur un critere, reponds 'unknown' (et non 'yes'). "
    "Reponds EXCLUSIVEMENT en JSON valide, sans texte autour."
)

# Schema attendu (passe a Ollama via le parametre `format`).
OUTPUT_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "criteria": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "verdict": {"type": "string", "enum": ["yes", "no", "unknown"]},
                    "evidence": {"type": "string"},
                },
                "required": ["name", "verdict"],
            },
        },
        "must_have_satisfied": {"type": "boolean"},
        "summary": {"type": "string"},
    },
    "required": ["criteria", "must_have_satisfied"],
}


def build_user_prompt(listing: Listing, profile: SearchProfile) -> str:
    criteria = profile.effective_criteria()
    features = json.dumps(listing.features, ensure_ascii=False) if listing.features else "{}"
    return (
        f"CRITERES A EVALUER : {json.dumps(criteria, ensure_ascii=False)}\n"
        f"EXIGENCES BLOQUANTES (must_have) : {json.dumps(profile.must_have, ensure_ascii=False)}\n\n"
        f"TITRE : {listing.title or ''}\n"
        f"PRIX : {listing.price or '?'} EUR | PIECES : {listing.rooms or '?'} | "
        f"SURFACE : {listing.surface_m2 or '?'} m2 | VILLE : {listing.city or '?'}\n"
        f"CARACTERISTIQUES : {features}\n"
        f'DESCRIPTION : """{listing.description or ""}"""\n\n'
        "Pour CHAQUE critere, donne un verdict yes/no/unknown et une courte citation "
        "justificative ('' si absente). Indique si toutes les exigences bloquantes sont "
        "satisfaites. Ajoute un resume d'une phrase en francais."
    )
