"""What the learning server does for each request; every AI call goes through the harness.

Tutor only dispatches. The work is done by services that each get what they need:
AiClient (calls, limits, logging), SkillProgress, RoundService, MissionService and
ReviewService, all sharing one TutorContext (session, settings, provider)."""

from __future__ import annotations

import logging
from collections.abc import Callable

from django.utils import timezone
from learnharness_protocol import (
    CodeSubmission,
    ErrorMessage,
    ReviewResult,
    StudentMessage,
    Submission,
)

from ..models import AiSettings, TutorSession
from ..providers import Provider, ProviderError, get_provider
from .ai_calls import AiClient
from .context import TutorContext
from .missions import MissionService
from .reviews import ReviewService
from .rounds import RoundService
from .skills import SkillProgress
from .tasks import (
    HISTORY_TURNS,
    TOO_FAST,
    UNAVAILABLE,
    Response,
    error_message,
)

__all__ = [
    "HISTORY_TURNS",
    "LOG",
    "Response",
    "TOO_FAST",
    "Tutor",
    "TutorContext",
    "UNAVAILABLE",
]


LOG = logging.getLogger(__name__)


class Tutor:
    def __init__(
        self,
        session: TutorSession,
        settings: AiSettings | None = None,
        provider: Provider | None = None,
    ) -> None:
        self.session = session
        self.settings = settings or AiSettings.load()
        # get_provider is looked up on each call, so tests can replace it on this module.
        self.context = TutorContext(
            session, self.settings, lambda: get_provider(self.settings), provider
        )
        self.ai = AiClient(self.context)
        self.skills = SkillProgress(session)
        self.rounds = RoundService(self.ai, self.skills)
        self.missions = MissionService(self.ai, self.skills, self.rounds)
        self.reviews = ReviewService(self.ai, self.skills)

    def handle(
        self, message: StudentMessage, on_chunk: Callable[[str], None] | None = None
    ) -> Response:
        self.session.last_activity = timezone.now()
        self.session.save(update_fields=["last_activity"])
        if self.ai.rate_limited():
            return error_message("rate_limited", TOO_FAST, retry_after=30)
        handlers: dict[str, Callable[[StudentMessage], Response]] = {
            "learn": self.rounds.learn,
            "explain": self.rounds.explain,
            "mission": self.missions.plan,
            "mission_step": self.missions.step,
            "project_plan": self.rounds.plan_project,
            "review": self.reviews.review_project,
        }
        try:
            if message.intent in handlers:
                return handlers[message.intent](message)
            return self.rounds.chat(message, on_chunk)
        except ProviderError:
            return error_message("model_unavailable", UNAVAILABLE, retry_after=10)

    def hint(self, task_id: str) -> Response:
        return self.reviews.hint(task_id)

    def review_submission(self, submission: Submission) -> ReviewResult | ErrorMessage:
        return self.reviews.review_submission(submission)

    def review_code(self, submission: CodeSubmission) -> ReviewResult | ErrorMessage:
        return self.reviews.review_code(submission)
