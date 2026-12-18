"""The learning server answers the scenarios of protocol/contract/responses.json as agreed."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from learnharness_protocol import LearningResponse, ReviewResult, StudentMessage, Submission
from mission_helpers import mission_plan_json
from tutor_helpers import PLAYER, ScriptedProvider, exercise_json

from tutor import engine
from tutor.models import TutorSession

CONTRACT = Path(__file__).parents[2] / "protocol" / "contract" / "responses.json"
SCENARIOS = json.loads(CONTRACT.read_text(encoding="utf-8"))["scenarios"]
# The child's file before the round; the released code keeps these lines.
STARTING_CODE = {"gdscript": PLAYER, "python": "# Mein Programm\n"}
CHOICES = [{"text": "Die X-Achse", "correct": True}, {"text": "Die Y-Achse", "correct": False}]
# What the scripted AI answers per scenario, and the right answer to its exercise.
AI: dict[str, tuple[dict[str, Any] | None, dict[str, Any]]] = {
    "chat": (None, {}),
    "explain": (
        exercise_json(kind="multiple_choice", code="", blanks=[], choices=CHOICES),
        {"choice": "a"},
    ),
    "mission_wish": (mission_plan_json("conditions"), {}),
    "learn_level_1": (
        exercise_json(kind="multiple_choice", code="", blanks=[], choices=CHOICES),
        {"choice": "a"},
    ),
    "learn_level_3_python": (
        exercise_json(
            skill="variables",
            code='{{1}}("Hallo")',
            blanks=[{"options": ["print", "input"], "answer": "print"}],
            new_file_content='# Mein Programm\n# Zeigt Hallo an\nprint("Hallo")\n',
        ),
        {"b1": "print"},
    ),
}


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


@pytest.mark.django_db
@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda scenario: scenario["name"])
def test_server_keeps_the_contract(
    session: TutorSession, scripted: dict[str, ScriptedProvider], scenario: dict[str, Any]
) -> None:
    answer, right = AI[scenario["name"]]
    scripted["provider"] = ScriptedProvider(
        chunks=["Welche Koordinate ändert sich?"], json_answers=[answer] if answer else []
    )
    tutor = engine.Tutor(session)
    code = STARTING_CODE[scenario["message"]["language"]]
    message = StudentMessage.model_validate(
        {"session_id": session.id, "project_id": "spiel", "code_excerpt": code}
        | scenario["message"]
    )
    response = tutor.handle(message)
    assert shape(response) == scenario["expect"]
    if "after_right_answer" in scenario:
        exercise_id = response.exercise.id
        review = tutor.review_submission(Submission(exercise_id=exercise_id, answers=right))
        assert shape(review) == scenario["after_right_answer"]
