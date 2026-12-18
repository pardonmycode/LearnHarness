"""Requests that arrive twice at the same moment end in one result, not in an HTTP 500."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import pytest
from django.db import IntegrityError
from django.test import Client
from tutor_helpers import auth_headers

from children import api
from children.models import ApiClient, Child, DeviceRequest

pytestmark = pytest.mark.django_db


def test_a_profile_registered_twice_at_once_answers_with_the_existing_one(
    client: Client, token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    profile_id = uuid4().hex

    def other_request_was_faster(profile: Any, device: ApiClient) -> None:
        Child.objects.create(profile_id=profile_id, pseudonym="Fuchs")
        raise IntegrityError("duplicate key")

    monkeypatch.setattr(api, "_register", other_request_was_faster)
    response = client.post(
        "/api/v1/children/",
        {"profile_id": profile_id, "pseudonym": "Fuchs", "experience_level": 0},
        content_type="application/json",
        **auth_headers(token),
    )
    assert response.status_code == 200 and response.json()["profile_id"] == profile_id


def test_a_device_request_is_approved_only_once() -> None:
    request = DeviceRequest.objects.create(name="PC 7", token_hash="a" * 64)
    first, second = (
        DeviceRequest.objects.get(pk=request.pk),
        DeviceRequest.objects.get(pk=request.pk),
    )
    assert first.approve() is not None
    assert second.approve() is None
    assert ApiClient.objects.filter(token_hash="a" * 64).count() == 1
