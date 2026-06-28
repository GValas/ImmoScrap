"""Throttling avec jitter pour rester discret face a l'anti-bot."""

from __future__ import annotations

import random
import time


def sleep_with_jitter(min_seconds: float, max_seconds: float) -> None:
    """Pause aleatoire dans [min, max] pour imiter un rythme humain."""
    if max_seconds <= 0:
        return
    lo = max(0.0, min_seconds)
    hi = max(lo, max_seconds)
    time.sleep(random.uniform(lo, hi))
