"""Shared texts, the response type and the error helper of the engine."""

from __future__ import annotations

from learnharness_protocol import ErrorMessage, LearningResponse, StudentMessage

UNAVAILABLE = "Der Lernhelfer kann gerade nicht antworten. Versuch es gleich noch einmal."


TOO_FAST = "Langsam – du hast gerade sehr viele Fragen gestellt. Warte kurz und denk selbst nach."


HISTORY_TURNS = 8


Response = LearningResponse | ErrorMessage


def protocol_at_least(message: StudentMessage, version: tuple[int, ...]) -> bool:
    """Whether the app speaks this protocol version; older apps reject newer fields."""
    try:
        own = tuple(int(part) for part in message.protocol_version.split("."))
    except ValueError:
        return False
    return own >= version


def error_message(code: str, message: str, retry_after: int | None = None) -> ErrorMessage:
    return ErrorMessage(code=code, message_for_child=message, retry_after=retry_after)
