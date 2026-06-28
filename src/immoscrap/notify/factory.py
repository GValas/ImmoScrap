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
        else:
            # Canaux additionnels (telegram, discord...) via apprise : a brancher ici.
            raise ValueError(f"Canal de notification inconnu : {ch!r}")
    return notifiers
