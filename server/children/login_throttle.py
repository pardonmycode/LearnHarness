"""Brute-force protection for the staff login (/admin/): after too many wrong passwords for
one user name, further attempts are refused for a while, even with the right password."""

from __future__ import annotations

import logging
from typing import Any

from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core.cache import cache
from django.dispatch import receiver
from django.http import HttpRequest

LOG = logging.getLogger(__name__)

MAX_FAILURES = 5
LOCK_SECONDS = 15 * 60


def _key(username: str | None) -> str:
    return "login-failures:" + (username or "").strip().casefold()


def is_locked(username: str | None) -> bool:
    return int(cache.get(_key(username), 0)) >= MAX_FAILURES


class ThrottledModelBackend(ModelBackend):
    def authenticate(
        self,
        request: HttpRequest | None,
        username: str | None = None,
        password: str | None = None,
        **kwargs: Any,
    ) -> Any:
        if is_locked(username):
            LOG.warning("Login for %r refused: too many wrong passwords", username)
            return None
        return super().authenticate(request, username=username, password=password, **kwargs)


@receiver(user_login_failed)
def _count_failure(sender: object, credentials: dict[str, Any], **kwargs: Any) -> None:
    key = _key(credentials.get("username"))
    if cache.add(key, 1, LOCK_SECONDS):
        return
    try:
        cache.incr(key)
    except ValueError:  # expired in between
        cache.set(key, 1, LOCK_SECONDS)


@receiver(user_logged_in)
def _reset_failures(sender: object, user: Any, **kwargs: Any) -> None:
    cache.delete(_key(user.get_username()))
