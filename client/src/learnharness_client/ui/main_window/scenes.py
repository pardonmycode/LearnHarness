"""The Godot scene of the open script, as a controller the main window owns."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from learnharness_protocol import ReviewResult, SceneEdit
from PyQt6.QtWidgets import QMessageBox, QWidget

from learnharness_client.domain.atomic_write import write_atomic
from learnharness_client.domain.project import Project
from learnharness_client.godot.scene_context import (
    FoundScene,
    find_scene,
    input_actions,
    project_files,
    python_files,
    read_scene,
    scene_context,
)
from learnharness_client.godot.scene_edit import SceneEditError, apply_scene_changes

from ...texts import T
from ..editor.editor_tabs import EditorTabs
from ..scene_tree_view import SceneTreeView

LOG = logging.getLogger(__name__)


@dataclass
class ScenePlan:
    """A checked scene change that is written once the code was written."""

    path: Path
    relative: str
    old_text: str
    new_text: str


class SceneController:
    """Godot scenes next to the scripts: shown, sent along and changed after a correct answer."""

    def __init__(
        self,
        parent: QWidget,
        scene_view: SceneTreeView,
        editor_tabs: EditorTabs,
        project: Callable[[], Project | None],
        status: Callable[[str], None],
    ) -> None:
        self._parent = parent
        self._view = scene_view
        self._editor_tabs = editor_tabs
        self._project = project
        self._status = status
        # The scene sent with the last request and the one an exercise may change.
        self._last_scene: FoundScene | None = None
        self._base: FoundScene | None = None

    def _relative_file(self) -> str | None:
        document = self._editor_tabs.current_document()
        project = self._project()
        if document is None or project is None:
            return None
        return document.path.relative_to(project.root).as_posix()

    def find_open_scene(self) -> FoundScene | None:
        project = self._project()
        if not project or project.language != "gdscript":
            return None
        relative = self._relative_file()
        return find_scene(project.root, relative) if relative else None

    def refresh_view(self) -> None:
        project = self._project()
        godot = bool(project) and project is not None and project.language == "gdscript"
        self._view.setVisible(godot)
        if godot:
            self._view.show_scene(self.find_open_scene())

    def request_context(self) -> dict[str, object]:
        """Scene and input map for a request; the scene is kept as the base of a change."""
        self._last_scene = None
        project = self._project()
        if not project:
            return {}
        if project.language == "python":
            # The helper puts new code into the right module instead of one long script.
            return {"project_files": python_files(project.root)}
        found = self.find_open_scene()
        self._last_scene = found
        return {
            "scene": scene_context(found) if found else None,
            "input_actions": input_actions(project.root),
            "project_files": project_files(project.root),
        }

    def keep_base(self) -> None:
        """Only an exercise that may change the scene remembers the scene it was made for."""
        self._base = self._last_scene

    def show_preview(self, edit: SceneEdit | None) -> None:
        if self._view.isVisible():
            self._view.show_preview(edit)

    def plan_edit(self, review: ReviewResult) -> ScenePlan | None | bool:
        """None: nothing to change. False: the change does not fit, so no file is written."""
        if not review.scene_edits:
            return None
        edit = review.scene_edits[0]
        base = self._base
        project = self._project()
        if project is None or base is None or base.relative != edit.path:
            LOG.warning("Rejected a scene edit for a scene that was not sent")
            self._problem(T.SCENE_DOES_NOT_FIT.format(file=edit.path))
            return False
        current = read_scene(project.root, edit.path)
        if current is None or current.text != base.text:
            self._problem(T.SCENE_CHANGED_MEANWHILE.format(file=edit.path))
            return False
        try:
            new_text = apply_scene_changes(current.text, list(edit.changes))
        except SceneEditError as exc:
            LOG.warning("Scene edit did not fit: %s", exc)
            self._problem(T.SCENE_DOES_NOT_FIT.format(file=edit.path))
            return False
        return ScenePlan(current.path, edit.path, current.text, new_text)

    def write(self, plan: ScenePlan) -> bool:
        """With a backup in the older versions, written in one go."""
        try:
            disk = plan.path.read_text(encoding="utf-8")
            if disk != plan.old_text:
                self._problem(T.SCENE_CHANGED_MEANWHILE.format(file=plan.relative))
                return False
            store = self._editor_tabs.store
            if store is not None:
                store.backup_manager.create(Path(plan.relative), disk.encode("utf-8"))
            write_atomic(plan.path, plan.new_text.encode("utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            self._problem(T.SCENE_WRITE_FAILED.format(file=plan.relative, error=exc))
            return False
        self._base = None
        self._status(T.SCENE_WRITTEN.format(file=plan.relative))
        self.refresh_view()
        return True

    def _problem(self, text: str) -> None:
        self._base = None
        self._view.show_preview(None)
        QMessageBox.warning(self._parent, T.SCENE_NOT_WRITTEN_TITLE, text)
