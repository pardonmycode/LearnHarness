"""A wish that belongs in another script: tell the app which one to open or create."""

from __future__ import annotations

from typing import Any

from learnharness_protocol import ErrorMessage, StudentMessage

from .. import harness
from .tasks import protocol_at_least

_OTHER_FILE = {
    True: "Das gehört in {file}. Öffne dieses Skript und frag dort noch einmal.",
    False: (
        "Das gehört in die Szene {file}. Hänge dort in Godot zuerst ein Skript an (Rechtsklick "
        "auf den obersten Knoten → Skript anhängen), öffne es hier und frag dort noch einmal."
    ),
}
# From this protocol version on the app reads "file" and opens or creates the script itself.
_FILE_IN_ERRORS = (1, 14)


def other_file_redirect(message: StudentMessage, open_file: Any) -> ErrorMessage | None:
    """The redirect for the planner's "open_file", or None if the wish fits the open file."""
    if message.language == "gdscript":
        other = harness.check_open_file(open_file, message.project_files, message.file)
        if not other:
            return None
        script = other.endswith(".gd")
        text = _OTHER_FILE[script].format(file=other)
        # A scene without a script cannot be opened here: the child attaches one in Godot.
        return _redirect(message, "open_other_file", text, other if script else None)
    module = harness.check_python_open_file(open_file, message.project_files, message.file)
    if not module:
        return None
    path, exists = module
    if exists:
        return _redirect(
            message, "open_other_file", harness.OTHER_PYTHON_FILE.format(file=path), path
        )
    # The app creates the file itself; the text is for older apps.
    return _redirect(message, "create_file", harness.NEW_PYTHON_FILE.format(file=path), path)


def _redirect(message: StudentMessage, code: str, text: str, file: str | None) -> ErrorMessage:
    """Older apps reject unknown fields, so they get only the text and the old code."""
    if not protocol_at_least(message, _FILE_IN_ERRORS):
        return ErrorMessage(code="open_other_file", message_for_child=text)
    return ErrorMessage(code=code, message_for_child=text, file=file)
