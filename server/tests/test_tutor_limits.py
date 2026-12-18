"""Limits that keep the code earned and the AI affordable: attempts, answers, calls, sessions."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone
from learnharness_protocol import ErrorMessage, StudentMessage, Submission
from tutor_helpers import ScriptedProvider, auth_headers, exercise_json

from children.models import ApiClient
from tutor import engine
from tutor.engine import submissions
from tutor.models import AiSettings, TutorSession


def _round(
    session: TutorSession, scripted: dict[str, ScriptedProvider]
) -> tuple[engine.Tutor, str]:
    scripted["provider"] = ScriptedProvider(json_answers=[exercise_json()])
    tutor = engine.Tutor(session)
    response = tutor.handle(
        StudentMessage(
            intent="learn",
            session_id=session.id,
            project_id="spiel",
            learning_level=3,
            file="player.gd",
            code_excerpt="extends CharacterBody2D\n\nvar speed = 200\n",
            message="Springen",
        )
    )
    return tutor, response.exercise.id


@pytest.mark.django_db
def test_after_three_wrong_answers_even_the_right_one_releases_nothing(
    session: TutorSession, scripted: dict[str, ScriptedProvider]
) -> None:
    tutor, exercise_id = _round(session, scripted)
    reviews = [
        tutor.review_submission(Submission(exercise_id=exercise_id, answers={"b1": wrong}))
        for wrong in ("func", "if", "func")
    ]
    assert [bool(review.per_item) for review in reviews] == [True, False, False]
    assert "neue Runde" in reviews[-1].feedback
    right = tutor.review_submission(Submission(exercise_id=exercise_id, answers={"b1": "var"}))
    assert right.correct is False and not right.generated_files


@pytest.mark.django_db
def test_right_answer_after_one_mistake_still_releases_the_code(
    session: TutorSession, scripted: dict[str, ScriptedProvider]
) -> None:
    tutor, exercise_id = _round(session, scripted)
    tutor.review_submission(Submission(exercise_id=exercise_id, answers={"b1": "if"}))
    right = tutor.review_submission(Submission(exercise_id=exercise_id, answers={"b1": "var"}))
    assert right.correct is True and right.generated_files


@pytest.mark.django_db
def test_submissions_are_rate_limited(
    session: TutorSession, scripted: dict[str, ScriptedProvider], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(submissions, "SUBMISSIONS_PER_MINUTE", 1)
    tutor, exercise_id = _round(session, scripted)
    tutor.review_submission(Submission(exercise_id=exercise_id, answers={"b1": "if"}))
    second = tutor.review_submission(Submission(exercise_id=exercise_id, answers={"b1": "var"}))
    assert isinstance(second, ErrorMessage) and second.code == "rate_limited"


@pytest.mark.django_db
def test_new_profile_ids_do_not_get_around_the_limit_of_a_device(
    scripted: dict[str, ScriptedProvider], settings: Any
) -> None:
    settings.TUTOR_AI_CALLS_PER_MINUTE_PER_DEVICE = 2
    device = ApiClient.objects.create(name="PC 1", token_hash="x" * 64)
    scripted["provider"] = ScriptedProvider(chunks=["Hallo"])
    answers = []
    for number in range(3):
        session = TutorSession.objects.create(
            profile_id=f"zufall-{number}", pseudonym="Fuchs", project_id="p", api_client=device
        )
        message = StudentMessage(session_id=session.id, project_id="p", message="Hi")
        answers.append(engine.Tutor(session).handle(message))
    assert isinstance(answers[-1], ErrorMessage) and answers[-1].code == "rate_limited"


@pytest.mark.django_db
def test_new_sessions_per_device_are_limited(client: Any, token: str, settings: Any) -> None:
    settings.TUTOR_SESSIONS_PER_MINUTE_PER_DEVICE = 1
    body = {
        "project_id": "spiel",
        "client_version": "0.1",
        "student_profile_id": "p1",
        "student_pseudonym": "Fuchs",
        "experience_level": 1,
    }
    statuses = [
        client.post(
            "/api/v1/sessions", body, content_type="application/json", **auth_headers(token)
        ).status_code
        for _ in range(2)
    ]
    assert statuses == [201, 429]


@pytest.mark.django_db
def test_old_sessions_and_their_exercises_are_purged(
    session: TutorSession, scripted: dict[str, ScriptedProvider]
) -> None:
    old = TutorSession.objects.create(profile_id="alt", pseudonym="Eule", project_id="p")
    TutorSession.objects.filter(pk=old.pk).update(
        last_activity=timezone.now() - timedelta(days=AiSettings.load().log_retention_days + 1)
    )
    _round(session, scripted)  # an AI call starts the daily cleanup
    assert not TutorSession.objects.filter(pk=old.pk).exists()
    assert TutorSession.objects.filter(pk=session.pk).exists()
