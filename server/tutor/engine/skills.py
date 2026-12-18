"""The child's progress per skill and the stages of the mission topics."""

from __future__ import annotations

from .. import harness
from ..models import ExerciseRecord, TutorSession


class SkillProgress:
    def __init__(self, session: TutorSession) -> None:
        self.session = session

    def topic_levels(self) -> dict[str, int]:
        child = self.session.child
        if child is None:
            return {}
        rows = child.skills.filter(skill_id__in=harness.MISSION_TOPICS)
        return {row.skill_id: row.level for row in rows}

    def start_topic(self, topic: str | None) -> int:
        """The child's stage; the first step of a topic marks it as started."""
        level = self.topic_levels().get(topic or "", 0)
        child = self.session.child
        if child is not None and topic is not None and level < 1:
            child.set_skill(topic, harness.SKILLS[topic], 1)
        return harness.stage_for(level)

    def advance_topic(self, topic: str) -> None:
        """The next stage starts after enough exercises of this stage solved at the first try."""
        child = self.session.child
        if child is None or topic not in harness.MISSION_TOPICS:
            self.raise_skill(topic)
            return
        row = child.skills.filter(skill_id=topic).first()
        if row is None or row.level < 1:
            child.set_skill(topic, harness.SKILLS[topic], 1)
            return
        if row.level >= 3:
            return
        solved = ExerciseRecord.objects.filter(
            session__child=child,
            intent="mission_step",
            skill_id=topic,
            solved_at__gte=row.updated_at,
            wrong_attempts=0,  # guessing until it fits does not count
        )
        count = sum(record.exercise.get("difficulty") == row.level for record in solved)
        if count >= harness.STAGE_UP_AFTER:
            child.set_skill(topic, harness.SKILLS[topic], row.level + 1)

    def raise_skill(self, skill_id: str) -> None:
        child = self.session.child
        if child is None or skill_id not in harness.SKILLS:
            return
        current = child.skills.filter(skill_id=skill_id).first()
        before = current.level if current else 0
        # Mission topics move up through their stages only, see advance_topic.
        ceiling = 1 if skill_id in harness.MISSION_TOPICS else 3
        level = max(before, min(ceiling, before + 1))
        child.set_skill(skill_id, harness.SKILLS[skill_id], level)
