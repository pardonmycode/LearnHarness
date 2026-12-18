from __future__ import annotations

from learnharness_protocol import (
    LEVEL_KINDS,
    MAX_LEVEL,
    MIN_LEVEL,
    SKILLS,
    TASK_LANGUAGES,
    TASK_SKILLS,
    TASKS,
    clamp_level,
)


def test_every_level_has_an_exercise_kind() -> None:
    assert sorted(LEVEL_KINDS) == list(range(MIN_LEVEL, MAX_LEVEL + 1))


def test_levels_are_clamped() -> None:
    assert [clamp_level(n) for n in (-3, 1, 7, 10, 99)] == [1, 1, 7, 10, 10]


def test_tasks_name_their_skill_by_the_shared_label() -> None:
    assert set(TASKS) == set(TASK_SKILLS) == set(TASK_LANGUAGES)
    for task_id, task in TASKS.items():
        assert task.id == task_id
        assert task.skill == SKILLS[TASK_SKILLS[task_id]]
