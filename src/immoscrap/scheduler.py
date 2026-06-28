"""Planification in-process (APScheduler).

Alternative au cron systeme (recommande en prod). Lance le pipeline selon
`schedule_cron` de la configuration. Process long a garder vivant.

Dependance optionnelle :
    pip install apscheduler
"""

from __future__ import annotations

from collections.abc import Callable

from immoscrap.config import Settings
from immoscrap.util.logging import get_logger

log = get_logger("immoscrap.scheduler")


def run_scheduler(settings: Settings, job: Callable[[], None]) -> None:
    """Execute `job` selon l'expression cron `settings.schedule_cron`."""
    try:
        from apscheduler.schedulers.blocking import BlockingScheduler
        from apscheduler.triggers.cron import CronTrigger
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "apscheduler non installe. Faire : pip install apscheduler "
            "(ou utiliser cron systeme : voir deploy/crontab.example)."
        ) from exc

    scheduler = BlockingScheduler(timezone="Europe/Paris")
    trigger = CronTrigger.from_crontab(settings.schedule_cron, timezone="Europe/Paris")
    scheduler.add_job(job, trigger, id="immoscrap-run", max_instances=1, coalesce=True)
    log.info("Scheduler demarre (cron='%s'). Ctrl-C pour arreter.", settings.schedule_cron)
    job()  # premier run immediat
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):  # pragma: no cover
        log.info("Scheduler arrete.")
