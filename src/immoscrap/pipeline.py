"""Orchestrateur d'un run : criteres -> fetch -> parse -> filtre -> dedup -> LLM -> notif.

Isolation des erreurs par profil ET par annonce : un scraper casse ou une annonce
malformee ne doit jamais interrompre le run en cours ni le run suivant.
"""

from __future__ import annotations

from tenacity import (
    Retrying,
    retry_if_exception_type,
    retry_if_not_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from immoscrap.config import SearchProfile, Settings
from immoscrap.fetch.base import (
    AntiBotBlocked,
    Fetcher,
    FetchError,
    FetchRequest,
    FetchResponse,
)
from immoscrap.fetch.url_builder import build_search_urls
from immoscrap.filters import passes_structured_filter
from immoscrap.match.base import Matcher
from immoscrap.models import Listing, ListingState, RunLog, utcnow
from immoscrap.notify.factory import make_notifiers
from immoscrap.parse.base import Parser
from immoscrap.storage.base import Storage
from immoscrap.util.logging import get_logger
from immoscrap.util.rate_limit import sleep_with_jitter

log = get_logger("immoscrap.pipeline")


class Pipeline:
    def __init__(
        self,
        settings: Settings,
        fetcher: Fetcher,
        parser: Parser,
        storage: Storage,
        matcher: Matcher | None,
    ) -> None:
        self.settings = settings
        self.fetcher = fetcher
        self.parser = parser
        self.storage = storage
        self.matcher = matcher

    def run(self, profiles: list[SearchProfile]) -> list[RunLog]:
        runs: list[RunLog] = []
        for profile in profiles:
            if not profile.enabled:
                continue
            try:
                runs.append(self._run_profile(profile))
            except Exception as exc:  # isolation par profil
                log.exception("Profil %s en echec : %s", profile.profile_id, exc)
                runs.append(
                    RunLog(profile_id=profile.profile_id, errors=[str(exc)], finished_at=utcnow())
                )
        return runs

    def _run_profile(self, profile: SearchProfile) -> RunLog:
        run = RunLog(profile_id=profile.profile_id)
        urls = build_search_urls(profile, self.settings.max_pages_per_search)

        for i, url in enumerate(urls):
            if i > 0:
                sleep_with_jitter(
                    self.settings.min_delay_seconds, self.settings.max_delay_seconds
                )
            try:
                resp = self._fetch_with_retry(FetchRequest(url=url))
            except AntiBotBlocked as exc:
                log.warning("[%s] bloque (anti-bot) : %s", profile.profile_id, exc)
                run.blocked = True
                run.errors.append(f"antibot: {exc}")
                break  # inutile d'insister ce run-ci
            except FetchError as exc:
                log.error("[%s] fetch echoue : %s", profile.profile_id, exc)
                run.errors.append(f"fetch: {exc}")
                continue

            listings = self.parser.parse_search_results(resp)
            run.fetched += len(listings)
            for listing in listings:
                try:
                    self._process_listing(listing, profile, run)
                except Exception as exc:  # isolation par annonce
                    log.warning("Annonce %s ignoree : %s", listing.listing_id, exc)
                    run.errors.append(f"listing {listing.listing_id}: {exc}")

        run.finished_at = utcnow()
        self.storage.log_run(run)
        log.info(
            "[%s] termine : fetched=%d filtered=%d new=%d changed=%d matched=%d notified=%d blocked=%s",
            profile.profile_id, run.fetched, run.filtered, run.new, run.changed,
            run.matched, run.notified, run.blocked,
        )
        return run

    def _fetch_with_retry(self, req: FetchRequest) -> FetchResponse:
        """Retente sur erreur reseau transitoire, mais JAMAIS sur un challenge anti-bot."""
        retrying = Retrying(
            retry=retry_if_exception_type(FetchError)
            & retry_if_not_exception_type(AntiBotBlocked),
            stop=stop_after_attempt(self.settings.fetch_retries + 1),
            wait=wait_exponential(multiplier=self.settings.fetch_backoff_base),
            reraise=True,
        )
        return retrying(self.fetcher.fetch, req)

    def _process_listing(
        self, listing: Listing, profile: SearchProfile, run: RunLog
    ) -> None:
        # 1) Filtre structure (gratuit) : retire avant tout calcul couteux.
        if not passes_structured_filter(listing, profile):
            run.filtered += 1
            return

        # 2) Dedup + detection de changement.
        state = self.storage.upsert_listing(listing)
        if state == ListingState.NEW:
            run.new += 1
        elif state == ListingState.CHANGED:
            run.changed += 1
        else:  # UNCHANGED -> aucun LLM
            return

        # 3) Matching qualitatif LLM (uniquement sur new/changed).
        if self.matcher is None:
            return
        match = self.matcher.evaluate(listing, profile)
        self.storage.save_match(match)
        if not match.passed:
            return
        run.matched += 1

        # 4) Notification (dedup par content_hash).
        if self.storage.already_notified(
            listing.listing_id, profile.profile_id, listing.content_hash
        ):
            return
        channels = profile.notify_channels or self.settings.default_notify_channels
        for notifier in make_notifiers(channels):
            notifier.notify(listing, match, profile)
        self.storage.mark_notified(
            listing.listing_id, profile.profile_id, listing.content_hash
        )
        run.notified += 1
