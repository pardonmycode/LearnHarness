"""Planning and running missions."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from learnharness_protocol import (
    ErrorMessage,
    LearningResponse,
    Mission,
    MissionStep,
    StudentMessage,
)

from children.models import LearningMission

from .. import harness
from .ai_calls import AiClient
from .file_redirects import other_file_redirect
from .rounds import RoundService
from .skills import SkillProgress
from .tasks import Response, error_message


class MissionService:
    """Planning missions from a wish and running their steps."""

    def __init__(self, ai: AiClient, skills: SkillProgress, rounds: RoundService) -> None:
        self.ai = ai
        self.skills = skills
        self.rounds = rounds

    def plan(self, message: StudentMessage) -> Response:
        levels = self.skills.topic_levels()
        # Without a wish of its own the child follows the learning order.
        topics = (
            harness.reachable_topics(levels)
            if message.mission_from_project
            else list(harness.MISSION_TOPICS)
        )
        extra = harness.topic_levels(levels)
        if message.mission_from_project:
            extra += (
                "\n\nDas Kind hat keinen eigenen Wunsch genannt. Wähle selbst den nächsten "
                "Baustein für <projekt> mit einem dieser Themen: " + ", ".join(topics)
            )

        def build(data: dict[str, Any]) -> tuple[Mission | ErrorMessage, str]:
            redirect = other_file_redirect(message, data.get("open_file"))
            if redirect is not None:
                return redirect, ""
            try_title = (
                "Starte dein Programm"
                if message.language == "python"
                else "Probiere es in Godot aus"
            )
            steps_data = harness.check_mission_plan(data, topics, try_title)
            mission = Mission(
                id=f"wunsch-{uuid4().hex[:10]}",
                title=str(data.get("title", "Deine Mission"))[:120] or "Deine Mission",
                goal=str(data.get("goal", "")),
                skill=data["skill"],
                steps=[
                    MissionStep.model_validate(
                        {"id": f"s{index}", "title": str(step["title"])[:200], "kind": step["kind"]}
                    )
                    for index, step in enumerate(steps_data, start=1)
                ],
            )
            text, _ = harness.filter_text(
                str(data.get("message", "")), self.ai.settings.max_code_lines_in_chat
            )
            return mission, text.strip()

        prompt = harness.user_prompt(message, extra=extra)
        (planned, text), _ = self.ai.call_json(
            "mission",
            self.ai.system("mission", message),
            [{"role": "user", "content": prompt}],
            harness.mission_schema(topics, other_file=True),
            build,
        )
        if isinstance(planned, ErrorMessage):
            return planned
        mission = planned
        self.ai.session.wish_missions = {
            **self.ai.session.wish_missions,
            mission.id: mission.model_dump(mode="json"),
        }
        self.ai.session.save(update_fields=["wish_missions"])
        return LearningResponse(
            mode="mission", message=text or f"Deine Mission: {mission.title}", mission=mission
        )

    def find(self, mission_id: str) -> Mission | None:
        stored = LearningMission.objects.prefetch_related("steps").filter(
            mission_id=mission_id, active=True
        )
        if stored:
            return stored[0].to_protocol(with_notes=True)
        data = self.ai.session.wish_missions.get(mission_id)
        return Mission.model_validate(data) if data else None

    def step(self, message: StudentMessage) -> Response:
        mission = self.find(message.mission_id or "")
        step = (
            next((s for s in mission.steps if s.id == message.mission_step_id), None)
            if mission
            else None
        )
        if mission is None or step is None:
            return error_message("unknown_step", "Diesen Missionsschritt kenne ich nicht.")
        if step.kind == "try":
            return LearningResponse(
                mode="explanation",
                message=(
                    "Speichere dein Skript und starte dein Programm."
                    if message.language == "python"
                    else "Speichere dein Skript und probiere es in Godot aus (F5)."
                ),
            )
        extra = harness.mission_step_context(mission, step)
        if step.note:
            extra += f"\nHinweis der Lehrkraft für diesen Schritt: {step.note}"
        topic = mission.skill if mission.skill in harness.MISSION_TOPICS else None
        stage = self.skills.start_topic(topic)
        extra += "\n\n" + harness.known_topics_note(self.skills.topic_levels(), topic)
        built = self.rounds.exercise_round(
            "mission_step",
            message,
            extra=extra,
            allow_code=step.kind == "exercise",
            prefix=f"mission_{mission.id}_{step.id}",
            stage=stage,
            topic=topic,
        )
        return LearningResponse(
            mode="exercise",
            message=built.message,
            exercise=built.exercise,
            scene_preview=harness.scene_preview(message.scene, built.scene_changes),
        )
