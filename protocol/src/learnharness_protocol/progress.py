"""Learning progress by skill, deliberately without a total score."""

from __future__ import annotations

from enum import IntEnum
from typing import Literal

from pydantic import Field

from .base import ProtocolModel


class SkillLevel(IntEnum):
    NOT_STARTED = 0
    WITH_HELP = 1
    ALMOST_INDEPENDENT = 2
    CONFIDENT = 3


class Skill(ProtocolModel):
    # Limits as in the server's database columns (checked by server/tests/test_column_limits.py).
    id: str = Field(min_length=1, max_length=64)
    label: str = Field(max_length=120)
    level: SkillLevel


class ProgressUpdate(ProtocolModel):
    type: Literal["progress_update"] = "progress_update"
    skills: list[Skill] = Field(default_factory=list)
