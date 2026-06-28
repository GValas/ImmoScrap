"""Construction des notifiers a partir de noms de canaux."""

from __future__ import annotations

from immoscrap.notify.base import Notifier


def make_notifiers(channels: list[str]) -> list[Notifier]:
    notifiers: list[Notifier] = []
    for ch in channels:
        name = ch.lower()
        if name == "console":
            from immoscrap.notify.console import ConsoleNotifier

            notifiers.append(ConsoleNotifier())
        elif name == "email":
            from immoscrap.notify.email_smtp import EmailNotifier

            notifiers.append(EmailNotifier())
        elif name == "apprise":
            # Canaux additionnels (telegram, discord, slack...) via IMMOSCRAP_APPRISE_URLS.
            from immoscrap.notify.apprise_notifier import AppriseNotifier

            notifiers.append(AppriseNotifier())
        else:
            raise ValueError(f"Canal de notification inconnu : {ch!r}")
    return notifiers
