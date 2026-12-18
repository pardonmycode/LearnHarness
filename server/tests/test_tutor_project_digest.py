"""A long project description goes to the AI as a compact version, made once per text."""

from __future__ import annotations

from typing import Any

import pytest
from learnharness_protocol import LearningResponse, StudentMessage
from tutor_helpers import ScriptedProvider

from tutor import engine, harness
from tutor.harness.checks import HarnessRejected
from tutor.models import AiCall, ProjectDigest, TutorSession

pytestmark = pytest.mark.django_db

LONG = "Mein Fuchs Fridolin sammelt Münzen im Wald und weicht Schleimen aus. " * 40
DIGEST = "- Spiel: Fuchs Fridolin sammelt Münzen im Wald\n- Gegner: Schleime"


def _chat(session: TutorSession, description: str, **extra: Any) -> LearningResponse:
    message = StudentMessage(
        intent="chat",
        session_id=session.id,
        project_id="spiel",
        language="python",
        project_description=description,
        message="Wie fange ich an?",
        **extra,
    )
    response = engine.Tutor(session).handle(message)
    assert isinstance(response, LearningResponse)
    return response


def test_long_description_is_sent_as_its_digest_and_made_only_once(
    session: TutorSession, scripted: dict[str, ScriptedProvider]
) -> None:
    provider = ScriptedProvider(chunks=["Los geht's!"], json_answers=[{"digest": DIGEST}])
    scripted["provider"] = provider
    _chat(session, LONG)
    _chat(session, LONG)
    digest_system, digest_messages = provider.calls[0]
    assert digest_system == harness.DIGEST_SYSTEM
    assert LONG.strip() in digest_messages[0]["content"]
    for system, _ in provider.calls[1:]:
        assert "Kurzfassung der Projektidee" in system and DIGEST in system
        assert LONG.strip() not in system
    assert len(provider.calls) == 3  # one digest, two answers
    assert ProjectDigest.objects.count() == 1
    assert AiCall.objects.filter(intent="digest").count() == 1


def test_short_description_and_project_planning_get_the_full_text(
    session: TutorSession, scripted: dict[str, ScriptedProvider]
) -> None:
    provider = ScriptedProvider(chunks=["Los!"])
    scripted["provider"] = provider
    _chat(session, "Mein Fuchs sammelt Gold.")
    assert "<projekt>\nMein Fuchs sammelt Gold.\n</projekt>" in provider.calls[0][0]
    assert not harness.needs_digest("project_plan", LONG)
    assert harness.needs_digest("mission", LONG)


def test_failed_digest_falls_back_to_the_full_text(
    session: TutorSession, scripted: dict[str, ScriptedProvider]
) -> None:
    code = {"digest": "def spiel():\n    pass"}
    provider = ScriptedProvider(chunks=["Los!"], json_answers=[code, code])
    scripted["provider"] = provider
    _chat(session, LONG)
    assert LONG.strip() in provider.calls[-1][0]
    assert ProjectDigest.objects.count() == 0


@pytest.mark.parametrize(
    "data", [{}, {"digest": "  "}, {"digest": "x" * 1201}, {"digest": "Nimm `print`"}]
)
def test_bad_digest_is_rejected(data: dict[str, str]) -> None:
    with pytest.raises(HarnessRejected):
        harness.check_digest(data)
