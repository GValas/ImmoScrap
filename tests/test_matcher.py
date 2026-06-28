"""Tests du matcher LLM avec un client Ollama simule (pas de modele requis)."""

from __future__ import annotations

import json

from immoscrap.config import SearchProfile
from immoscrap.match.ollama_matcher import OllamaMatcher
from immoscrap.models import Listing


class FakeOllama:
    def __init__(self, payload: dict) -> None:
        self._payload = payload
        self.last_kwargs: dict = {}

    def chat(self, *args, **kwargs):
        self.last_kwargs = kwargs
        return {"message": {"content": json.dumps(self._payload)}}


def _listing() -> Listing:
    return Listing(
        listing_id="L1", title="Maison", description="...", price=500000,
        rooms=5, surface_m2=120, city="Lyon", content_hash="h1",
    )


def _profile(threshold: float = 0.6) -> SearchProfile:
    return SearchProfile(
        profile_id="p1", criteria=["calme", "lumineux", "jardin"],
        must_have=["jardin"], match_threshold=threshold,
    )


def test_passes_when_all_yes():
    payload = {
        "criteria": [
            {"name": "calme", "verdict": "yes"},
            {"name": "lumineux", "verdict": "yes"},
            {"name": "jardin", "verdict": "yes"},
        ],
        "must_have_satisfied": True,
        "summary": "ok",
    }
    m = OllamaMatcher(client=FakeOllama(payload))
    res = m.evaluate(_listing(), _profile())
    assert res.score == 1.0
    assert res.passed is True


def test_fails_when_must_have_unsatisfied():
    payload = {
        "criteria": [{"name": "calme", "verdict": "yes"}],
        "must_have_satisfied": False,
    }
    res = OllamaMatcher(client=FakeOllama(payload)).evaluate(_listing(), _profile())
    assert res.passed is False


def test_unknown_lowers_score_below_threshold():
    payload = {
        "criteria": [
            {"name": "calme", "verdict": "unknown"},
            {"name": "lumineux", "verdict": "unknown"},
            {"name": "jardin", "verdict": "unknown"},
        ],
        "must_have_satisfied": True,
    }
    res = OllamaMatcher(client=FakeOllama(payload)).evaluate(_listing(), _profile())
    assert res.score < 0.6
    assert res.passed is False


def test_vision_path_uses_vision_model_and_passes_images():
    payload = {"criteria": [{"name": "lumineux", "verdict": "yes"}], "must_have_satisfied": True}
    client = FakeOllama(payload)
    m = OllamaMatcher(client=client, vision_model="vision:7b")
    # On appelle directement le coeur LLM avec des images simulees.
    m._call_llm("prompt", images=[b"\x89PNG"])
    assert client.last_kwargs["model"] == "vision:7b"
    assert client.last_kwargs["messages"][1].get("images") == [b"\x89PNG"]


def test_text_path_uses_text_model_without_images():
    payload = {"criteria": [{"name": "calme", "verdict": "yes"}], "must_have_satisfied": True}
    client = FakeOllama(payload)
    OllamaMatcher(client=client, model="text:7b")._call_llm("prompt")
    assert client.last_kwargs["model"] == "text:7b"
    assert "images" not in client.last_kwargs["messages"][1]


def test_malformed_response_does_not_crash():
    class BadOllama:
        def chat(self, *a, **k):
            return {"message": {"content": "pas du json"}}

    res = OllamaMatcher(client=BadOllama()).evaluate(_listing(), _profile())
    assert res.passed is False
    assert res.reasons.get("error") == "llm_parse_error"
