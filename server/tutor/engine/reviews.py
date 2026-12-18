"""Hints and checking of submissions."""

from __future__ import annotations

from typing import Any

from django.db.models import F
from django.utils import timezone
from learnharness_protocol import (
    TASK_LANGUAGES,
    TASK_SKILLS,
    TASKS,
    CodeSubmission,
    ErrorMessage,
    GeneratedFile,
    LearningResponse,
    ReviewItem,
    ReviewResult,
    SceneEdit,
    StudentMessage,
    Submission,
)

from .. import harness
from ..models import ExerciseRecord
from ..providers import ProviderError
from .ai_calls import AiClient
from .skills import SkillProgress
from .submissions import (
    LOCKED,
    MAX_WRONG_ATTEMPTS,
    NOT_YET,
    NOT_YET_MARKED,
    submissions_too_fast,
)
from .tasks import TOO_FAST, UNAVAILABLE, Response, error_message


class ReviewService:
    """Hints, checking answers (by the server alone) and feedback on code."""

    def __init__(self, ai: AiClient, skills: SkillProgress) -> None:
        self.ai = ai
        self.skills = skills

    def hint(self, task_id: str) -> Response:
        task = TASKS.get(task_id)
        if task is None:
            return error_message("unknown_task", "Diese Aufgabe kenne ich nicht.")
        if self.ai.rate_limited():
            return error_message("rate_limited", TOO_FAST, retry_after=30)
        level = min(4, int(self.ai.session.hint_levels.get(task_id, 0)) + 1)
        language = TASK_LANGUAGES.get(task_id, "gdscript")
        message = StudentMessage(
            intent="chat",
            language=language,
            session_id=self.ai.session.id,
            project_id=self.ai.session.project_id,
            message=f"Ich brauche einen Tipp für die Aufgabe (Stufe {level}).",
        )
        prompt = harness.user_prompt(message, task=f"{task.title}: {task.instructions}")
        try:
            text, _ = self.ai.call_stream(
                "hint",
                self.ai.system("hint", hint_level=level, language=language),
                [{"role": "user", "content": prompt}],
                None,
            )
        except ProviderError:
            return error_message("model_unavailable", UNAVAILABLE, retry_after=10)
        self.ai.session.hint_levels = {**self.ai.session.hint_levels, task_id: level}
        self.ai.session.save(update_fields=["hint_levels"])
        return LearningResponse(mode="hint", message=text, hint_level=level)

    def review_submission(self, submission: Submission) -> ReviewResult | ErrorMessage:
        """Checked by the server alone: the AI never sees nor decides the answer."""
        record = ExerciseRecord.objects.filter(
            id=submission.exercise_id, session=self.ai.session
        ).first()
        if record is None:
            return error_message("unknown_exercise", "Diese Aufgabe kenne ich nicht (mehr).")
        if submissions_too_fast(self.ai.session.id):
            return error_message("rate_limited", TOO_FAST, retry_after=30)
        if record.solved_at is None and record.wrong_attempts >= MAX_WRONG_ATTEMPTS:
            # Guessing through the options must not release the code.
            return ReviewResult(correct=False, feedback=LOCKED)
        results = harness.check_answers(record.answers, submission.answers)
        correct = all(results.values())
        per_item = [ReviewItem(id=key, correct=value) for key, value in results.items()]
        if not correct:
            if record.solved_at is not None:
                return ReviewResult(correct=False, feedback=NOT_YET)
            ExerciseRecord.objects.filter(pk=record.pk).update(
                wrong_attempts=F("wrong_attempts") + 1
            )
            if record.wrong_attempts + 1 >= MAX_WRONG_ATTEMPTS:
                return ReviewResult(correct=False, feedback=LOCKED)
            # Which blank is wrong only after the first try, so blanks cannot be probed one by one.
            first_try = record.wrong_attempts == 0
            return ReviewResult(
                correct=False,
                per_item=per_item if first_try else [],
                feedback=NOT_YET_MARKED if first_try else NOT_YET,
            )
        generated: list[GeneratedFile] = []
        if record.generated_content and record.generated_path:
            generated.append(
                GeneratedFile(
                    path=record.generated_path,
                    content=harness.apply_typed_answers(
                        record.generated_content,
                        str(record.exercise.get("code") or ""),
                        record.answers,
                        submission.answers,
                    ),
                    explanation="Die Kommentare im Code erklären jede neue Zeile.",
                )
            )
        scene_edits = (
            [
                SceneEdit(
                    path=record.scene_path,
                    changes=record.scene_changes,
                    explanation=harness.SCENE_EXPLANATION,
                )
            ]
            if record.scene_path and record.scene_changes and generated
            else []
        )
        if record.solved_at is None:
            record.solved_at = timezone.now()
            record.save(update_fields=["solved_at"])
            if record.intent == "mission_step":
                self.skills.advance_topic(record.skill_id)
            else:
                self.skills.raise_skill(record.skill_id)
        return ReviewResult(
            correct=True,
            per_item=per_item,
            feedback=record.explanation or "Richtig!",
            generated_files=generated,
            scene_edits=scene_edits,
        )

    def review_project(self, message: StudentMessage) -> Response:
        """Feedback on the open script; it never changes the child's progress."""
        code = message.code_excerpt or ""
        if not code.strip():
            return error_message("no_code", "Öffne zuerst das Skript, das ich prüfen soll.")
        task = None if message.project_description else TASKS.get(message.current_task or "")
        line_count = len(code.splitlines())
        findings = (
            harness.scene_findings(
                message.scene,
                message.input_actions,
                message.project_files,
                code,
                message.excerpt_start_line or 1,
            )
            if message.language == "gdscript"
            else harness.logic_findings(message.file, code, message.excerpt_start_line or 1)
        )
        found_lines = {line for _, line in findings if line is not None}

        def build(data: dict[str, Any]) -> LearningResponse:
            feedback, _ = harness.filter_text(
                str(data.get("feedback", "")), self.ai.settings.max_code_lines_in_chat
            )
            if not feedback.strip():
                raise harness.HarnessRejected("Rückmeldung fehlt")
            lines = found_lines | {
                number
                for number in data.get("marked_lines") or []
                if isinstance(number, int) and not isinstance(number, bool)
                if 1 <= number <= line_count
            }
            return LearningResponse(
                mode="review", message=feedback.strip(), marked_lines=sorted(lines)[:20]
            )

        extra = harness.chat_topics_note(self.skills.topic_levels(), subject="deine Rückmeldung")
        if findings:
            extra = harness.findings_text(findings) + "\n\n" + extra
        prompt = harness.user_prompt(
            message, task=f"{task.title}: {task.instructions}" if task else None, extra=extra
        )
        response, _ = self.ai.call_json(
            "review",
            self.ai.system("review", message),
            [{"role": "user", "content": prompt}],
            harness.PROJECT_REVIEW_SCHEMA,
            build,
        )
        return response

    def review_code(self, submission: CodeSubmission) -> ReviewResult | ErrorMessage:
        task = TASKS.get(submission.task_id)
        if task is None:
            return error_message("unknown_task", "Diese Aufgabe kenne ich nicht.")
        if self.ai.rate_limited():
            return error_message("rate_limited", TOO_FAST, retry_after=30)
        language = TASK_LANGUAGES.get(task.id, "gdscript")
        message = StudentMessage(
            intent="chat",
            language=language,
            session_id=self.ai.session.id,
            project_id=self.ai.session.project_id,
            file=submission.file,
            code_excerpt=submission.content[:16_000],
            excerpt_start_line=1,
            message="Bitte prüfe meinen Code für die Aufgabe.",
        )
        prompt = harness.user_prompt(message, task=f"{task.title}: {task.instructions}")

        def build(data: dict[str, Any]) -> ReviewResult:
            feedback, _ = harness.filter_text(
                str(data.get("feedback", "")), self.ai.settings.max_code_lines_in_chat
            )
            lines = [int(n) for n in data.get("marked_lines", []) if isinstance(n, int) and n > 0]
            return ReviewResult(
                correct=bool(data.get("correct")),
                feedback=feedback.strip() or "Ich habe mir deinen Code angesehen.",
                marked_lines=lines[:20],
            )

        try:
            review, _ = self.ai.call_json(
                "review",
                self.ai.system("review", language=language),
                [{"role": "user", "content": prompt}],
                harness.REVIEW_SCHEMA,
                build,
            )
        except ProviderError:
            return error_message("model_unavailable", UNAVAILABLE, retry_after=10)
        if review.correct:
            self.skills.raise_skill(TASK_SKILLS.get(task.id, "movement"))
        return review
