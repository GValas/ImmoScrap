"""Matcher qualitatif via un LLM local servi par Ollama.

Le score final est calcule EN CODE a partir des verdicts par critere (yes/unknown/no),
plutot que de faire confiance a un score libre du modele : plus reproductible et reglable.

Dependance optionnelle (import paresseux) :
    pip install -e ".[llm]"   (et un modele : `ollama pull qwen2.5:7b`)

Pour les tests, injecter un `client` compatible (methode .chat(...) renvoyant
{"message": {"content": "<json>"}}).
"""

from __future__ import annotations

import json
from typing import Any, Protocol

from immoscrap.config import SearchProfile
from immoscrap.match.base import Matcher
from immoscrap.match.prompts import (
    OUTPUT_SCHEMA,
    SYSTEM_PROMPT,
    build_user_prompt,
)
from immoscrap.models import Listing, MatchResult
from immoscrap.util.logging import get_logger

log = get_logger(__name__)

_VERDICT_WEIGHT = {"yes": 1.0, "unknown": 0.3, "no": 0.0}


class OllamaClient(Protocol):
    def chat(self, *args: Any, **kwargs: Any) -> Any: ...


class OllamaMatcher(Matcher):
    def __init__(
        self,
        model: str = "qwen2.5:7b",
        host: str = "http://localhost:11434",
        client: OllamaClient | None = None,
        vision_model: str = "qwen2.5vl:7b",
        max_photos: int = 3,
    ) -> None:
        self.model = model
        self.host = host
        self._client = client
        self.vision_model = vision_model
        self.max_photos = max_photos

    def _get_client(self) -> OllamaClient:
        if self._client is None:
            try:
                import ollama
            except ImportError as exc:  # pragma: no cover - depend de l'install
                raise RuntimeError(
                    "ollama non installe. Faire : pip install -e '.[llm]'"
                ) from exc
            self._client = ollama.Client(host=self.host)
        return self._client

    def evaluate(self, listing: Listing, profile: SearchProfile) -> MatchResult:
        user_prompt = build_user_prompt(listing, profile)
        images = self._maybe_load_images(listing) if profile.use_vision else None
        parsed = self._call_llm(user_prompt, images=images)

        if parsed is None:
            # Echec irrecuperable : on ne plante jamais le run.
            return MatchResult(
                listing_id=listing.listing_id,
                profile_id=profile.profile_id,
                score=0.0,
                passed=False,
                reasons={"error": "llm_parse_error"},
                model=self.model,
                content_hash=listing.content_hash,
            )

        score, must_ok = self._score(parsed)
        passed = score >= profile.match_threshold and must_ok
        return MatchResult(
            listing_id=listing.listing_id,
            profile_id=profile.profile_id,
            score=round(score, 3),
            passed=passed,
            reasons=parsed,
            model=self.model,
            content_hash=listing.content_hash,
        )

    # --- internes ---------------------------------------------------------

    def _maybe_load_images(self, listing: Listing) -> list[bytes] | None:
        """Telecharge quelques photos pour le modele vision (best-effort)."""
        urls = listing.photo_urls[: self.max_photos]
        if not urls:
            return None
        try:
            import httpx
        except ImportError:  # pragma: no cover
            return None
        images: list[bytes] = []
        for url in urls:
            try:
                r = httpx.get(url, timeout=20)
                if r.status_code == 200:
                    images.append(r.content)
            except Exception:  # pragma: no cover - reseau
                continue
        return images or None

    def _call_llm(self, user_prompt: str, images: list[bytes] | None = None) -> dict | None:
        client = self._get_client()
        model = self.vision_model if images else self.model
        user_msg: dict = {"role": "user", "content": user_prompt}
        if images:
            user_msg["images"] = images
        for attempt in range(2):  # 1 retry sur echec de parse
            try:
                resp = client.chat(
                    model=model,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        user_msg,
                    ],
                    format=OUTPUT_SCHEMA,
                    options={"temperature": 0},
                )
                content = _extract_content(resp)
                return json.loads(content)
            except (json.JSONDecodeError, KeyError, TypeError) as exc:
                log.warning("Reponse LLM illisible (tentative %d) : %s", attempt + 1, exc)
            except Exception as exc:  # pragma: no cover - erreurs reseau/ollama
                log.error("Appel Ollama en echec : %s", exc)
                return None
        return None

    @staticmethod
    def _score(parsed: dict) -> tuple[float, bool]:
        criteria = parsed.get("criteria") or []
        if not criteria:
            return 0.0, bool(parsed.get("must_have_satisfied", False))
        total = sum(
            _VERDICT_WEIGHT.get(str(c.get("verdict", "unknown")).lower(), 0.3)
            for c in criteria
        )
        score = total / len(criteria)
        must_ok = bool(parsed.get("must_have_satisfied", True))
        return score, must_ok


def _extract_content(resp: Any) -> str:
    """Tolere les reponses dict (client ollama) et objets (.message.content)."""
    if isinstance(resp, dict):
        return resp["message"]["content"]
    return resp.message.content  # type: ignore[no-any-return]
