"""Shared constants and rules of the main window."""

from __future__ import annotations

from pathlib import PurePosixPath

from learnharness_protocol import GODOT_TASK_ID, PYTHON_TASK_ID

from learnharness_client.domain.limits import MAX_FILE_CONTEXT
from learnharness_client.domain.path_guard import fold_case

__all__ = ["GODOT_TASK_ID", "MAX_FILE_CONTEXT", "PYTHON_TASK_ID", "is_target_file"]


def is_target_file(path: str, target: str | None) -> bool:
    """Generated code may only go into the file the child chose for this round."""
    if target is None:
        return False
    normalized = PurePosixPath(path.replace("\\", "/")).as_posix().removeprefix("./")
    return fold_case(normalized) == fold_case(target)
