"""Counters per minute in the cache, for limits that need no database rows."""

from __future__ import annotations

from django.conf import settings
from django.core.cache import cache

from children.models import ApiClient


def over_limit(key: str, per_minute: int) -> bool:
    """Counts one more event for key; True once there were more than per_minute in a minute."""
    full_key = f"rate:{key}"
    if cache.add(full_key, 1, 60):
        return per_minute < 1
    try:
        count = cache.incr(full_key)
    except ValueError:  # expired between add and incr
        cache.set(full_key, 1, 60)
        count = 1
    return count > per_minute


def sessions_too_fast(client: ApiClient | None) -> bool:
    """New sessions per PC; each one would otherwise start a fresh limit per child."""
    who = str(client.pk) if client is not None else "no-token"
    return over_limit(f"sessions:{who}", settings.TUTOR_SESSIONS_PER_MINUTE_PER_DEVICE)
