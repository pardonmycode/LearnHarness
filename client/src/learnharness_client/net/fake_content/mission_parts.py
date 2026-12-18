"""Building blocks of the demo missions."""

from __future__ import annotations

from dataclasses import dataclass, field

from learnharness_protocol import Choice, Mission, MultipleChoiceExercise
from learnharness_protocol.exercises import Exercise


@dataclass(frozen=True, slots=True)
class MissionStepContent:
    message: str
    exercise: Exercise | None = None
    answers: dict[str, str] = field(default_factory=dict)
    code: str | None = None  # released after a correct answer (exercise steps only)


@dataclass(frozen=True, slots=True)
class MissionContent:
    mission: Mission
    keywords: tuple[str, ...]
    steps: dict[str, MissionStepContent]
    language: str = "gdscript"


def mission_exercise_id(mission_id: str, step_id: str) -> str:
    return f"mission_{mission_id}_{step_id}"


def generic_mission_step(mission_id: str, step_id: str) -> MissionStepContent:
    """For missions a teacher created in the administration: the fake server cannot know
    their content, so it asks one general question (a real learning server uses the notes)."""
    return MissionStepContent(
        message=(
            "Diese Mission hat deine Lehrkraft angelegt. Der Übungsserver kennt ihren Inhalt "
            "nicht genau – der echte Lernserver erklärt dir hier den Schritt."
        ),
        exercise=MultipleChoiceExercise(
            id=mission_exercise_id(mission_id, step_id),
            skill="Mission",
            difficulty=1,
            prompt="Wie gehst du bei einem neuen Schritt am besten vor?",
            choices=[
                Choice(id="right", text="In kleinen Teilen bauen und nach jedem Teil ausprobieren"),
                Choice(id="wrong", text="Alles auf einmal schreiben und erst am Ende testen"),
            ],
        ),
        answers={"choice": "right"},
    )
