"""Changes made with a device token are traceable, and missions follow the child's group."""

from __future__ import annotations

import json

import pytest
from django.test import Client
from tutor_helpers import auth_headers

from children.models import ApiClient, Child, LearningGroup, LearningMission, ProgressEvent


@pytest.fixture
def device_token() -> str:
    return ApiClient.issue("PC 3")[1]


@pytest.mark.django_db
def test_rename_and_unlock_name_the_device_in_the_history(
    client: Client, device_token: str
) -> None:
    child = Child.objects.create(pseudonym="Fuchs")
    headers = auth_headers(device_token)
    client.patch(
        f"/api/v1/children/{child.pk}/",
        json.dumps({"pseudonym": "Eule"}),
        content_type="application/json",
        **headers,
    )
    client.post(
        f"/api/v1/children/{child.pk}/unlock/",
        {"level": 4},
        content_type="application/json",
        **headers,
    )
    rename = ProgressEvent.objects.get(child=child, kind=ProgressEvent.Kind.RENAME)
    assert rename.label == "Fuchs → Eule" and rename.device.name == "PC 3"
    level = ProgressEvent.objects.filter(child=child, kind=ProgressEvent.Kind.LEVEL).first()
    assert level is not None and level.value == 4 and level.device.name == "PC 3"


@pytest.mark.django_db
@pytest.mark.parametrize("assigned", ["inactive", "other_group"])
def test_missions_the_child_cannot_see_cannot_be_marked_done(
    client: Client, device_token: str, assigned: str
) -> None:
    blue, red = LearningGroup.objects.create(name="Blau"), LearningGroup.objects.create(name="Rot")
    child = Child.objects.create(pseudonym="Fuchs", group=blue)
    mission = LearningMission.objects.create(
        mission_id="m1", title="Sterne", active=assigned != "inactive"
    )
    if assigned == "other_group":
        mission.groups.add(red)
    response = client.post(
        f"/api/v1/children/{child.pk}/missions/m1/done/", **auth_headers(device_token)
    )
    assert response.status_code == 404
    assert not ProgressEvent.objects.filter(kind=ProgressEvent.Kind.MISSION).exists()
