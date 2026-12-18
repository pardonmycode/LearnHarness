"""Demo rounds for one skill; the rounds are in data/focus.json."""

from __future__ import annotations

from dataclasses import dataclass

from learnharness_protocol import FillBlanksExercise

from .data_files import load


@dataclass(frozen=True, slots=True)
class FocusRound:
    label: str
    exercise: FillBlanksExercise
    answers: dict[str, str]
    code: str


FOCUS_ROUNDS: dict[str, FocusRound] = {
    skill: FocusRound(
        label=data["label"],
        exercise=FillBlanksExercise.model_validate({**data["exercise"], "skill": skill}),
        answers=data["answers"],
        code=data["code"],
    )
    for skill, data in load("focus.json").items()
}
