"""The project description the AI gets: a long one as its compact version, made once."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from learnharness_protocol import StudentMessage

from .. import harness
from ..models import ProjectDigest
from ..providers import ProviderError

if TYPE_CHECKING:
    from .ai_calls import AiClient

LOG = logging.getLogger(__name__)


def description_for_ai(ai: AiClient, intent: str, message: StudentMessage) -> dict[str, Any]:
    """The project description for the system prompt: a long one as its compact version,
    condensed once through the AI and kept."""
    description = message.project_description
    if not description or not harness.needs_digest(intent, description):
        return {"description": description}
    key = harness.description_hash(description)
    stored = ProjectDigest.objects.filter(description_hash=key).first()
    if stored is not None:
        return {"description": stored.digest, "digest": True}
    prompt = "Projektidee des Kindes:\n<projekt>\n{}\n</projekt>".format(
        description.replace("</projekt>", "</ projekt>")
    )
    try:
        digest, _ = ai.call_json(
            "digest",
            harness.DIGEST_SYSTEM,
            [{"role": "user", "content": prompt}],
            harness.DIGEST_SCHEMA,
            harness.check_digest,
        )
    except (ProviderError, harness.HarnessRejected) as exc:
        LOG.warning("No digest of the project description: %s", exc)
        return {"description": description}
    ProjectDigest.objects.get_or_create(description_hash=key, defaults={"digest": digest})
    return {"description": digest, "digest": True}
