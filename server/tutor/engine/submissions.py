"""Limits on answering an exercise, so the code is earned and cannot be guessed."""

from __future__ import annotations

from django.core.cache import cache

# After this many wrong answers the exercise is locked; a new round brings a new one.
MAX_WRONG_ATTEMPTS = 3
SUBMISSIONS_PER_MINUTE = 20

NOT_YET_MARKED = "Noch nicht ganz. Schau dir die markierten Stellen noch einmal an."
NOT_YET = "Noch nicht ganz. Lies die Aufgabe noch einmal in Ruhe."
LOCKED = (
    "Das war jetzt oft geraten. Diese Aufgabe ist geschlossen – starte eine neue Runde, "
    "dann bekommst du eine neue Aufgabe."
)


def submissions_too_fast(session_id: str) -> bool:
    """More than SUBMISSIONS_PER_MINUTE answers in one session within a minute."""
    key = f"tutor:submissions:{session_id}"
    cache.add(key, 0, 60)
    try:
        count = cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, 60)
        count = 1
    return count > SUBMISSIONS_PER_MINUTE
