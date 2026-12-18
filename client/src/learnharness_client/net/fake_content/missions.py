"""The demo missions; their steps, exercises and code are in data/missions.json."""

from __future__ import annotations

from typing import Any

from learnharness_protocol import Mission

from .data_files import exercise, load
from .mission_parts import MissionContent, MissionStepContent, mission_exercise_id


def _step(mission_id: str, step_id: str, data: dict[str, Any]) -> MissionStepContent:
    task = data.get("exercise")
    return MissionStepContent(
        message=data["message"],
        exercise=(
            exercise(task, id=mission_exercise_id(mission_id, step_id), skill="Mission")
            if task
            else None
        ),
        answers=data.get("answers", {}),
        code=data.get("code"),
    )


def _mission(data: dict[str, Any]) -> MissionContent:
    mission = Mission.model_validate(data["mission"])
    return MissionContent(
        mission=mission,
        keywords=tuple(data["keywords"]),
        steps={key: _step(mission.id, key, step) for key, step in data["steps"].items()},
        language=data["language"],
    )


MISSIONS: dict[str, MissionContent] = {
    content.mission.id: content for content in map(_mission, load("missions.json"))
}
# Written into the child's script by the offline LearnAgent for Python projects.
PYTHON_GREETING_CODE: str = MISSIONS["python_greeting"].steps["greet"].code or ""


def find_mission(wish: str, language: str = "gdscript") -> MissionContent:
    if language == "python":
        return MISSIONS["python_greeting"]
    lowered = wish.casefold()
    for content in MISSIONS.values():
        if any(keyword in lowered for keyword in content.keywords):
            return content
    return MISSIONS["double_jump"]
