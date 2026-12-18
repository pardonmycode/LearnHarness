"""Central data: groups, pseudonymous children, their skills and API access tokens.

Data protection: only pseudonyms are stored. The mapping pseudonym → real child stays
with the teacher (e.g. on paper), not in this database.
"""

from __future__ import annotations

from learnharness_protocol import MAX_LEVEL, MIN_LEVEL

from .child import Child, ProgressEvent, SkillProgress
from .common import (
    ExperienceLevel,
    LearningGroup,
    SkillLevel,
    hash_token,
    mission_id_validator,
    new_profile_id,
)
from .devices import ApiClient, DeviceRequest
from .missions import LearningMission, LearningMissionQuerySet, LearningMissionStep

__all__ = [
    "ApiClient",
    "Child",
    "DeviceRequest",
    "ExperienceLevel",
    "LearningGroup",
    "LearningMission",
    "LearningMissionQuerySet",
    "LearningMissionStep",
    "MAX_LEVEL",
    "MIN_LEVEL",
    "ProgressEvent",
    "SkillLevel",
    "SkillProgress",
    "hash_token",
    "mission_id_validator",
    "new_profile_id",
]
