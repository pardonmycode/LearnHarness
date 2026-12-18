"""The staff login is locked for a user name after too many wrong passwords."""

from __future__ import annotations

import pytest
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client

from children import login_throttle


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    cache.clear()


@pytest.mark.django_db
def test_right_password_is_refused_after_too_many_wrong_ones() -> None:
    User.objects.create_user("lehrerin", password="ein-langes-passwort")
    for _ in range(login_throttle.MAX_FAILURES):
        assert authenticate(username="lehrerin", password="falsch") is None
    assert authenticate(username="Lehrerin", password="ein-langes-passwort") is None


@pytest.mark.django_db
def test_a_successful_login_resets_the_count() -> None:
    User.objects.create_user("lehrer", password="ein-langes-passwort")
    for _ in range(login_throttle.MAX_FAILURES - 1):
        authenticate(username="lehrer", password="falsch")
    assert Client().login(username="lehrer", password="ein-langes-passwort")
    for _ in range(login_throttle.MAX_FAILURES - 1):
        authenticate(username="lehrer", password="falsch")
    assert not login_throttle.is_locked("lehrer")
