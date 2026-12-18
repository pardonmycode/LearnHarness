"""Offline exercises for the ten LearnAgent levels, in Godot and in Python.

The exercises and their answers are sample data in fake_content/data/levels.json."""

from __future__ import annotations

from typing import Any

from learnharness_protocol import LEVEL_KINDS, SKILLS
from learnharness_protocol.exercises import Exercise

from ..fake_content.data_files import exercise, load

# The fixed practice rounds are dropdown exercises.
FILL_LEVELS = tuple(level for level, kind in LEVEL_KINDS.items() if kind == "fill_blanks")
_ROUNDS: dict[str, dict[str, dict[str, Any]]] = load("levels.json")
_PREFIXES = {"godot": "learn_level", "python": "learn_python"}
_SKILLS = {"godot": SKILLS["movement"], "python": SKILLS["variables"]}


def level_exercise(language: str, level: int) -> Exercise:
    data = _ROUNDS[language][str(level)]["exercise"]
    return exercise(data, id=f"{_PREFIXES[language]}_{level}", skill=_SKILLS[language])


def level_answers(language: str, level: int) -> dict[str, Any]:
    entry = _ROUNDS[language].get(str(level))
    return dict(entry["answers"]) if entry else {}


def is_right(language: str, level: int, given: dict[str, Any]) -> bool:
    expected = level_answers(language, level)
    return bool(expected) and all(given.get(key) == value for key, value in expected.items())
