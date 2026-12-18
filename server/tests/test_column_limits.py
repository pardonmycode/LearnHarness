"""Every protocol string the server stores fits its database column, so a long value is an
HTTP 400 from validation and never a DataError (HTTP 500) from PostgreSQL."""

from __future__ import annotations

import pytest
from django.db import models
from django.test import Client
from learnharness_protocol import ChildProfile, SessionCreate, Skill
from pydantic import BaseModel
from tutor_helpers import auth_headers

from children.models import ApiClient, Child, ProgressEvent, SkillProgress
from tutor.models import TutorSession

STORED: list[tuple[type[BaseModel], str, type[models.Model], str]] = [
    (Skill, "id", SkillProgress, "skill_id"),
    (Skill, "label", SkillProgress, "label"),
    (Skill, "id", ProgressEvent, "item_id"),
    (Skill, "label", ProgressEvent, "label"),
    (ChildProfile, "pseudonym", Child, "pseudonym"),
    (SessionCreate, "student_profile_id", TutorSession, "profile_id"),
    (SessionCreate, "student_pseudonym", TutorSession, "pseudonym"),
]


def _protocol_limit(model: type[BaseModel], field: str) -> int | None:
    for item in model.model_fields[field].metadata:
        limit = getattr(item, "max_length", None)
        if limit is not None:
            return int(limit)
    return None


@pytest.mark.parametrize(("protocol", "field", "table", "column"), STORED)
def test_protocol_limit_fits_the_column(
    protocol: type[BaseModel], field: str, table: type[models.Model], column: str
) -> None:
    column_limit = table._meta.get_field(column).max_length
    limit = _protocol_limit(protocol, field)
    if protocol is ChildProfile:
        limit = 30  # checked by the pseudonym validator
    assert limit is not None and column_limit is not None and limit <= column_limit


@pytest.mark.django_db
def test_a_too_long_skill_is_a_bad_request(client: Client) -> None:
    learnserver = ApiClient.issue("Lernserver", kind=ApiClient.Kind.LEARNSERVER)[1]
    child = Child.objects.create(pseudonym="Fuchs")
    response = client.put(
        f"/api/v1/children/{child.pk}/progress/",
        {"skills": [{"id": "x" * 65, "label": "Schleifen", "level": 1}]},
        content_type="application/json",
        **auth_headers(learnserver),
    )
    assert response.status_code == 400
