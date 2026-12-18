"""Exercise answers cannot be guessed: few attempts, no per-blank oracle, a rate limit."""

from __future__ import annotations

import pytest
from learnharness_protocol import ErrorMessage, StudentMessage, Submission
from tutor_helpers import ScriptedProvider, exercise_json

from tutor import engine
from tutor.engine import submissions
from tutor.models import TutorSession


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
