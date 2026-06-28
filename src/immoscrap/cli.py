"""Points d'entree CLI (typer) : init-db, run-once, test-fetch, list-listings."""

from __future__ import annotations

import typer

from immoscrap.config import Settings, load_search_profiles
from immoscrap.fetch.base import FetchRequest
from immoscrap.fetch.factory import make_fetcher
from immoscrap.parse.seloger import SeLogerParser
from immoscrap.pipeline import Pipeline
from immoscrap.storage.sqlite_store import SqliteStorage
from immoscrap.util.logging import setup_logging

app = typer.Typer(help="ImmoScrap : scraping immobilier + matching qualitatif LLM local.")


def _settings(config: str) -> Settings:
    setup_logging()
    return Settings.load(config)


def _build_matcher(settings: Settings, enable_llm: bool):
    if not enable_llm:
        return None
    from immoscrap.match.ollama_matcher import OllamaMatcher

    return OllamaMatcher(
        model=settings.ollama_model,
        host=settings.ollama_host,
        vision_model=settings.ollama_vision_model,
    )


def _execute_run(settings: Settings, llm: bool, profile: str = "") -> list:
    """Construit le pipeline et execute un run complet. Reutilise par run-once/schedule."""
    storage = SqliteStorage(settings.db_path)
    storage.init_db()
    profiles = load_search_profiles(settings.searches_path)
    if profile:
        profiles = [p for p in profiles if p.profile_id == profile]
    if not profiles:
        raise RuntimeError("Aucun profil a executer.")

    fetcher = make_fetcher(settings)
    pipeline = Pipeline(
        settings=settings,
        fetcher=fetcher,
        parser=SeLogerParser(),
        storage=storage,
        matcher=_build_matcher(settings, llm),
    )
    try:
        return pipeline.run(profiles)
    finally:
        fetcher.close()


@app.command("init-db")
def init_db(config: str = "config/settings.yaml") -> None:
    """Cree le schema SQLite."""
    settings = _settings(config)
    storage = SqliteStorage(settings.db_path)
    storage.init_db()
    typer.echo(f"Base initialisee : {settings.db_path}")


@app.command("run-once")
def run_once(
    config: str = "config/settings.yaml",
    llm: bool = typer.Option(False, help="Activer le matching LLM (Ollama requis)."),
    profile: str = typer.Option("", help="Limiter a un profile_id."),
) -> None:
    """Execute un run complet du pipeline."""
    settings = _settings(config)
    try:
        runs = _execute_run(settings, llm, profile)
    except RuntimeError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=1) from exc
    for r in runs:
        typer.echo(
            f"[{r.profile_id}] fetched={r.fetched} filtered={r.filtered} "
            f"new={r.new} changed={r.changed} matched={r.matched} "
            f"notified={r.notified} blocked={r.blocked}"
        )


@app.command("schedule")
def schedule(
    config: str = "config/settings.yaml",
    llm: bool = typer.Option(True, help="Activer le matching LLM (Ollama requis)."),
) -> None:
    """Lance le pipeline en boucle selon schedule_cron (APScheduler)."""
    settings = _settings(config)
    from immoscrap.scheduler import run_scheduler

    def job() -> None:
        try:
            _execute_run(settings, llm)
        except Exception:  # pragma: no cover - ne jamais tuer le scheduler
            from immoscrap.util.logging import get_logger

            get_logger("immoscrap.cli").exception("Run planifie en echec")

    run_scheduler(settings, job)


@app.command("test-fetch")
def test_fetch(url: str, config: str = "config/settings.yaml") -> None:
    """Recupere une URL via le backend configure et diagnostique le resultat."""
    settings = _settings(config)
    fetcher = make_fetcher(settings)
    try:
        resp = fetcher.fetch(FetchRequest(url=url))
        has_next_data = "__NEXT_DATA__" in resp.html
        parser = SeLogerParser()
        n = len(parser.parse_search_results(resp))
        typer.echo(
            f"status={resp.status} | __NEXT_DATA__={'oui' if has_next_data else 'NON'} "
            f"| annonces_parsees={n} | taille_html={len(resp.html)}"
        )
    finally:
        fetcher.close()


@app.command("list-listings")
def list_listings(config: str = "config/settings.yaml", limit: int = 20) -> None:
    """Affiche les annonces stockees."""
    settings = _settings(config)
    storage = SqliteStorage(settings.db_path)
    storage.init_db()
    for listing in storage.all_listings()[:limit]:
        typer.echo(
            f"{listing.listing_id} | {listing.price} EUR | {listing.rooms}p | "
            f"{listing.city or ''} | {listing.title or ''}"
        )


if __name__ == "__main__":
    app()
