"""One builder per exercise kind; the right answers stay on the server."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from learnharness_protocol import (
    Blank,
    Choice,
    FillBlanksExercise,
    MultipleChoiceExercise,
    TextBlank,
    TextBlanksExercise,
)
from learnharness_protocol.exercises import Exercise

from .errors import HarnessRejected
from .exercise_kinds import build_find_bug, build_ordering

MAX_TYPED_BLANKS = 2
MAX_TYPED_ANSWER = 40
MAX_CHOICES = 6

Built = tuple[Exercise, dict[str, Any]]
# data from the AI, exercise id, skill label, task text, code with {{1}} blanks
Builder = Callable[[dict[str, Any], str, str, str, str], Built]


def _numbered_to_ids(code: str, count: int) -> str:
    """{{1}} in the AI's code becomes {{b1}}, the id the app uses."""
    for index in range(1, count + 1):
        code = code.replace(f"{{{{{index}}}}}", f"{{{{b{index}}}}}")
    return code


def _check_blanks_in_code(code: str, blank_ids: list[str]) -> None:
    if not blank_ids or any(f"{{{{{blank_id}}}}}" not in code for blank_id in blank_ids):
        raise HarnessRejected("Lückencode passt nicht zu den Lücken")


def fill_blanks(
    data: dict[str, Any], exercise_id: str, skill: str, prompt: str, code: str
) -> Built:
    blanks: list[Blank] = []
    answers: dict[str, Any] = {}
    for index, blank in enumerate(data.get("blanks") or [], start=1):
        options = [str(option) for option in blank.get("options", []) if str(option).strip()]
        answer = str(blank.get("answer", ""))
        if answer not in options:
            options.append(answer)
        if len(set(options)) < 2:
            raise HarnessRejected("Lücke mit weniger als zwei Möglichkeiten")
        blanks.append(Blank(id=f"b{index}", options=sorted(set(options), key=options.index)))
        answers[f"b{index}"] = answer
    code = _numbered_to_ids(code, len(blanks))
    _check_blanks_in_code(code, [blank.id for blank in blanks])
    exercise = FillBlanksExercise(
        id=exercise_id, skill=skill, difficulty=2, prompt=prompt, code=code, blanks=blanks
    )
    return exercise, answers


def text_blanks(
    data: dict[str, Any], exercise_id: str, skill: str, prompt: str, code: str
) -> Built:
    """Blanks the child types; every accepted spelling stays on the server."""
    blanks_data = data.get("blanks") or []
    if not 1 <= len(blanks_data) <= MAX_TYPED_BLANKS:
        raise HarnessRejected("Tippaufgabe braucht ein bis zwei Lücken")
    answers: dict[str, Any] = {}
    for index, blank in enumerate(blanks_data, start=1):
        answer = str(blank.get("answer", "")).strip()
        if not answer or len(answer) > MAX_TYPED_ANSWER:
            raise HarnessRejected("Tippantwort fehlt oder ist zu lang")
        others = [str(item).strip() for item in blank.get("alternatives") or []]
        answers[f"b{index}"] = [answer, *[item for item in others if item]]
    blanks = [TextBlank(id=blank_id) for blank_id in answers]
    code = _numbered_to_ids(code, len(blanks))
    _check_blanks_in_code(code, list(answers))
    exercise = TextBlanksExercise(
        id=exercise_id, skill=skill, difficulty=3, prompt=prompt, code=code, blanks=blanks
    )
    return exercise, answers


def multiple_choice(
    data: dict[str, Any], exercise_id: str, skill: str, prompt: str, code: str
) -> Built:
    choices_data = data.get("choices") or []
    correct = [index for index, choice in enumerate(choices_data) if choice.get("correct")]
    if len(choices_data) < 2 or len(correct) != 1:
        raise HarnessRejected("Auswahlaufgabe braucht genau eine richtige Antwort")
    choices = [
        Choice(id=chr(ord("a") + index), text=str(choice.get("text", "")))
        for index, choice in enumerate(choices_data[:MAX_CHOICES])
    ]
    exercise = MultipleChoiceExercise(
        id=exercise_id, skill=skill, difficulty=1, prompt=prompt, code=code or None, choices=choices
    )
    return exercise, {"choice": chr(ord("a") + correct[0])}


def _ordering(data: dict[str, Any], exercise_id: str, skill: str, prompt: str, _code: str) -> Built:
    return build_ordering(data, exercise_id, skill, prompt)


def _find_bug(data: dict[str, Any], exercise_id: str, skill: str, prompt: str, _code: str) -> Built:
    return build_find_bug(data, exercise_id, skill, prompt)


# Keyed by ExerciseKind; the kind asked for may come from a stage or a LearnAgent level.
BUILDERS: dict[str, Builder] = {
    "multiple_choice": multiple_choice,
    "fill_blanks": fill_blanks,
    "text_blanks": text_blanks,
    "ordering": _ordering,
    "find_bug": _find_bug,
}
