"""Tests de chargement de configuration (precedence env > yaml)."""

from __future__ import annotations

from pathlib import Path

from immoscrap.config import Settings, load_search_profiles


def _write_yaml(tmp_path: Path) -> Path:
    p = tmp_path / "settings.yaml"
    p.write_text("fetch_backend: fake\nollama_model: from_yaml\n", encoding="utf-8")
    return p


def test_yaml_is_used_when_no_env(tmp_path, monkeypatch):
    monkeypatch.delenv("IMMOSCRAP_FETCH_BACKEND", raising=False)
    monkeypatch.delenv("IMMOSCRAP_OLLAMA_MODEL", raising=False)
    s = Settings.load(_write_yaml(tmp_path))
    assert s.fetch_backend == "fake"
    assert s.ollama_model == "from_yaml"


def test_env_overrides_yaml(tmp_path, monkeypatch):
    monkeypatch.setenv("IMMOSCRAP_FETCH_BACKEND", "playwright")
    s = Settings.load(_write_yaml(tmp_path))
    assert s.fetch_backend == "playwright"      # env prime
    assert s.ollama_model == "from_yaml"        # non surcharge -> yaml


def test_load_profiles(tmp_path):
    p = tmp_path / "searches.yaml"
    p.write_text(
        "profiles:\n"
        "  - profile_id: x\n"
        "    property_types: [maison]\n"
        "    wishes: 'calme, lumineux'\n",
        encoding="utf-8",
    )
    profiles = load_search_profiles(p)
    assert len(profiles) == 1
    # criteria derive du texte libre quand non fourni
    assert profiles[0].effective_criteria() == ["calme", "lumineux"]
