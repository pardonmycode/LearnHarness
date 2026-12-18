"""The user message to the AI: one small rule per section, in a fixed order."""

from __future__ import annotations

from collections.abc import Callable

from learnharness_protocol import SKILLS, StudentMessage

from .rules import LANGUAGES
from .scene_prompt import (
    ACTIONS_HEADER,
    FILES_INTENTS,
    SCENE_HEADER,
    files_text,
    scene_tree_text,
)
from .tags import tag

Section = Callable[[StudentMessage], str | None]


def _file(message: StudentMessage) -> str | None:
    return f"Datei: {message.file}" if message.file else None


def _code(message: StudentMessage) -> str | None:
    if message.code_excerpt:
        start = message.excerpt_start_line or 1
        return f"Code ab Zeile {start}:\n" + tag("code", message.code_excerpt)
    if message.intent in ("learn", "mission", "mission_step"):
        return "Code der Datei:\n" + tag("code", "")
    return None


def _scene(message: StudentMessage) -> str | None:
    if message.language != "gdscript" or message.scene is None:
        return None
    return SCENE_HEADER + "\n" + tag("szene", scene_tree_text(message.scene))


def _actions(message: StudentMessage) -> str | None:
    # Explaining selected code needs the scene, but not the keys of the whole project.
    if message.language != "gdscript" or message.intent == "explain":
        return None
    if message.scene is None and not message.input_actions:
        return None
    actions = ", ".join(message.input_actions) or "(keine eigenen)"
    return ACTIONS_HEADER + "\n" + tag("eingaben", actions)


def _files(message: StudentMessage) -> str | None:
    if message.intent not in FILES_INTENTS:
        return None
    if message.language == "gdscript":
        return "Szenen und Skripte des Projekts:\n" + tag(
            "dateien", files_text(message.project_files)
        )
    files = "\n".join(message.project_files) or "(keine)"
    return "Python-Dateien des Projekts:\n" + tag("dateien", files)


def _error(message: StudentMessage) -> str | None:
    if not message.last_error:
        return None
    source = LANGUAGES[message.language]["error_source"]
    return (
        f"Letzte bekannte Fehlermeldung aus {source}. Sie kann schon behoben sein: Prüfe das am "
        "Code, soweit er zu sehen ist, und sag ehrlich, wenn du es nicht sicher weißt.\n"
        + tag("fehler", message.last_error)
    )


def _done_missions(message: StudentMessage) -> str | None:
    if not message.project_done_missions:
        return None
    finished = "\n".join(f"- {title}" for title in message.project_done_missions)
    return "Schon geschaffte Missionen:\n" + tag("fertige_missionen", finished)


def _project_talk(message: StudentMessage) -> str | None:
    """Only planning the project sees the talk about it so far."""
    if message.intent != "project_plan":
        return None
    parts = []
    if message.project_turns:
        talk = "\n".join(
            f"Frage: {turn.question}\nAntwort: {turn.answer}" for turn in message.project_turns
        )
        parts.append("Bisheriges Gespräch über das Projekt:\n" + tag("gespraech", talk))
    if message.project_skipped_questions:
        skipped = "\n".join(f"- {question}" for question in message.project_skipped_questions)
        parts.append(
            "Diese Fragen wollte das Kind nicht beantworten:\n" + tag("uebersprungen", skipped)
        )
    if message.project_question:
        parts.append("Deine letzte Rückfrage:\n" + tag("frage", message.project_question))
    return "\n\n".join(parts) or None


def _skill_focus(message: StudentMessage) -> str | None:
    if not message.skill_focus:
        return None
    label = SKILLS.get(message.skill_focus, message.skill_focus)
    return f"Übungsschwerpunkt: {label} (hier braucht das Kind noch Übung)"


CONTEXT_SECTIONS: tuple[Section, ...] = (
    _file,
    _code,
    _scene,
    _actions,
    _files,
    _error,
    _done_missions,
    _project_talk,
    _skill_focus,
)


def _started_by_button(message: StudentMessage) -> bool:
    """Then the message is only a step id or repeats the description."""
    return (
        message.intent in ("mission_step", "review")
        or message.mission_from_project
        or message.project_hint_level is not None
        or (message.intent == "project_plan" and not message.project_question)
    )


def user_prompt(message: StudentMessage, *, task: str | None = None, extra: str = "") -> str:
    parts = [f"Aktuelle Aufgabe: {task}"] if task else []
    parts += [text for section in CONTEXT_SECTIONS if (text := section(message))]
    if extra:
        parts.append(extra)
    if not _started_by_button(message):
        parts.append("Nachricht des Kindes:\n" + tag("kind", message.message))
    return "\n\n".join(parts)
