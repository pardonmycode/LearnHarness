"""The offline helper answers the scenarios of protocol/contract/responses.json like the server."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from learnharness_protocol import (
    LearningResponse,
    ReviewResult,
    StudentMessage,
    Submission,
)
from pytestqt.qtbot import QtBot

from learnharness_client.net import fake_content
from learnharness_client.net.fake_tutor_client import FakeTutorClient
from learnharness_client.net.fake_tutor_client.level_content import level_answers

CONTRACT = Path(__file__).parents[3] / "protocol" / "contract" / "responses.json"
SCENARIOS = json.loads(CONTRACT.read_text(encoding="utf-8"))["scenarios"]
LEVEL_SETS = {"gdscript": "godot", "python": "python"}


def shape(response: Any) -> dict[str, Any]:
    if isinstance(response, ReviewResult):
        return {
            "type": "ReviewResult",
            "correct": response.correct,
            "generated_files": len(response.generated_files),
        }
    assert isinstance(response, LearningResponse), response
    return {
        "type": "LearningResponse",
        "mode": response.mode,
        "exercise": response.exercise.kind if response.exercise else None,
        "mission": response.mission is not None,
    }


def right_answers(message: StudentMessage, response: LearningResponse) -> dict[str, Any]:
    if message.intent == "explain":
        return {"choice": "right"}
    assert message.learning_level is not None and response.exercise is not None
    return level_answers(LEVEL_SETS[message.language], message.learning_level)


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda scenario: scenario["name"])
def test_offline_helper_keeps_the_contract(qtbot: QtBot, scenario: dict[str, Any]) -> None:
    client = FakeTutorClient(delay_ms=1)
    message = StudentMessage.model_validate(
        {"session_id": "s", "project_id": "p"} | scenario["message"]
    )
    with qtbot.waitSignal(client.stream_finished, timeout=2000) as answer:
        client.send_message(message)
    response = answer.args[0]
    assert shape(response) == scenario["expect"]
    if "after_right_answer" in scenario:
        submission = Submission(
            exercise_id=response.exercise.id, answers=right_answers(message, response)
        )
        with qtbot.waitSignal(client.review_received, timeout=2000) as review:
            client.submit_exercise(submission)
        assert shape(review.args[0]) == scenario["after_right_answer"]


def test_demo_data_are_valid_protocol_content() -> None:
    """Loading checks every exercise and mission in data/*.json against the protocol."""
    assert fake_content.MISSIONS and fake_content.FOCUS_ROUNDS and fake_content.EXPLANATIONS
    for content in fake_content.MISSIONS.values():
        step_ids = {step.id for step in content.mission.steps}
        assert set(content.steps) <= step_ids, content.mission.id
