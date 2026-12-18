"""What the terminal needs from the main window: open files on disk and the Godot program."""

from __future__ import annotations

from learnharness_client.config import AppSettings
from learnharness_client.godot.paths import find_godot_on_path

from ..editor.editor_tabs import EditorTabs


def save_open_files(editor_tabs: EditorTabs) -> bool:
    """Scripts import each other, so every open file must be on disk as shown."""
    for editor, document in list(editor_tabs.documents.items()):
        if document.dirty and not editor_tabs.save_editor(editor):
            return False
    return True


def godot_program(settings: AppSettings) -> str:
    return settings.godot_path or find_godot_on_path()
