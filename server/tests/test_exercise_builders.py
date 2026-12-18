"""Every exercise kind of the protocol has exactly one builder on the server."""

from __future__ import annotations

from typing import get_args

from learnharness_protocol import ExerciseKind

from tutor.harness.exercise_builders import BUILDERS


def test_every_exercise_kind_has_a_builder() -> None:
    assert set(BUILDERS) == set(get_args(ExerciseKind))
