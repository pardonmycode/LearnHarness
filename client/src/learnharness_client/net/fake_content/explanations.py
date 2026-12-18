"""Demo explanations of code; the texts are in data/explanations.json."""

from __future__ import annotations

from dataclasses import dataclass

from learnharness_protocol import Choice, MultipleChoiceExercise

from .data_files import load


@dataclass(frozen=True, slots=True)
class Explanation:
    text: str
    question: str
    right: str
    wrong: str


_DATA = load("explanations.json")
EXPLANATIONS: dict[str, Explanation] = {
    key: Explanation(**fields) for key, fields in _DATA["topics"].items()
}
GENERIC_EXPLANATION = Explanation(**_DATA["generic"])
PYTHON_EXPLANATION = Explanation(**_DATA["python"])


def find_explanation(
    question: str, code: str, language: str = "gdscript"
) -> tuple[str, Explanation]:
    """Pick the topic named in the question first, then one that occurs in the code."""
    if language == "python":
        return "python", PYTHON_EXPLANATION
    for text in (question, code):
        for key, explanation in EXPLANATIONS.items():
            if key in text:
                return key, explanation
    return "generic", GENERIC_EXPLANATION


def explanation_question(key: str, explanation: Explanation) -> MultipleChoiceExercise:
    return MultipleChoiceExercise(
        id=f"explain_{key}",
        skill="Code verstehen",
        difficulty=1,
        prompt=explanation.question,
        choices=[
            Choice(id="right", text=explanation.right),
            Choice(id="wrong", text=explanation.wrong),
        ],
    )
