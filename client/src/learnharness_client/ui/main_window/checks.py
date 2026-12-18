"""Syntax checks for Godot and Python, and the Godot log."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtWidgets import QDockWidget, QMessageBox, QWidget

from learnharness_client.config import AppSettings
from learnharness_client.domain.path_guard import fold_case
from learnharness_client.domain.project import Project
from learnharness_client.domain.python_check import check_python
from learnharness_client.godot.log_reader import default_log_path, read_recent_errors
from learnharness_client.godot.output_parser import GodotMessage
from learnharness_client.godot.paths import find_godot_on_path
from learnharness_client.godot.syntax_check import SyntaxChecker

from ...texts import T
from ..editor.editor_tabs import EditorTabs
from ..panels.problems_panel import Problem, ProblemsPanel


class CheckController:
    """Syntax checks and log reading; findings go to the problems panel."""

    def __init__(
        self,
        parent: QWidget,
        settings: AppSettings,
        editor_tabs: EditorTabs,
        problems_panel: ProblemsPanel,
        problems_dock: QDockWidget,
        project: Callable[[], Project | None],
        status: Callable[[str, int], None],
    ) -> None:
        self._parent = parent
        self._settings = settings
        self._editor_tabs = editor_tabs
        self._problems_panel = problems_panel
        self._problems_dock = problems_dock
        self._project = project
        self._status = status
        self._file = ""
        self.syntax_checker = SyntaxChecker(parent)
        self.syntax_checker.finished.connect(self._syntax_check_finished)
        self.syntax_checker.failed.connect(self._syntax_check_failed)

    @property
    def project(self) -> Project | None:
        return self._project()

    def _relative_current_file(self) -> str | None:
        document = self._editor_tabs.current_document()
        if document is None or self.project is None:
            return None
        return document.path.relative_to(self.project.root).as_posix()

    def run_syntax_check(self) -> None:
        document = self._editor_tabs.current_document()
        if not self.project or document is None:
            QMessageBox.information(self._parent, T.SYNTAX_CHECK, T.OPEN_FILE_FIRST)
            return
        if self.project.language == "python":
            self._run_python_check()
            return
        # Without a setting, use Godot from PATH (typical on Linux: godot4 from the package).
        godot = self._settings.godot_path or find_godot_on_path()
        if not godot:
            QMessageBox.information(self._parent, T.SYNTAX_CHECK, T.GODOT_NOT_SET)
            return
        # Godot reads the file from disk, so it must see the same state as the editor.
        if document.dirty and not self._editor_tabs.save_current():
            return
        self._file = document.path.relative_to(self.project.root).as_posix()
        if self.syntax_checker.start(godot, self.project.root, document.path):
            self._status(T.GODOT_CHECK_RUNNING.format(file=document.path.name), 10_000)

    def _run_python_check(self) -> None:
        """Checks the text in the editor; the child's code is parsed but never run."""
        editor = self._editor_tabs.current_editor()
        relative = self._relative_current_file()
        if editor is None or relative is None:
            return
        found = check_python(editor.toPlainText(), relative)
        self._problems_panel.clear_source(T.SOURCE_PYTHON_CHECK)
        editor.set_error_lines([problem.line for problem in found])
        if not found:
            self._status(T.PYTHON_CHECK_OK.format(file=relative), 8000)
            return
        for problem in found:
            self._problems_panel.add_problem(
                Problem(relative, problem.line, problem.message, T.SOURCE_PYTHON_CHECK)
            )
        self._problems_dock.setVisible(True)
        self._status(T.PYTHON_CHECK_ERROR.format(line=found[0].line), 8000)

    def _syntax_check_finished(self, messages: list[GodotMessage]) -> None:
        file = self._file
        self._problems_panel.clear_source(T.SOURCE_GODOT_CHECK)
        editor = self._editor_tabs.current_editor()
        if editor:
            editor.set_error_lines(
                [m.line for m in messages if fold_case(m.file) == fold_case(file)]
            )
        if not messages:
            self._status(T.GODOT_CHECK_OK.format(file=file), 8000)
            return
        self._add_godot_messages(messages, T.SOURCE_GODOT_CHECK)
        self._status(T.GODOT_CHECK_ERRORS.format(count=len(messages)), 8000)

    def _syntax_check_failed(self, reason: str) -> None:
        self._status(T.GODOT_CHECK_FAILED.format(reason=reason), 8000)

    def read_godot_log(self) -> None:
        if not self.project:
            QMessageBox.information(self._parent, T.READ_GODOT_LOG, T.OPEN_PROJECT_FIRST)
            return
        log_path = default_log_path(self.project.name)
        if log_path is None or not log_path.is_file():
            QMessageBox.information(self._parent, T.READ_GODOT_LOG, T.GODOT_LOG_MISSING)
            return
        try:
            messages = read_recent_errors(log_path)
        except OSError as exc:
            QMessageBox.warning(self._parent, T.READ_GODOT_LOG, str(exc))
            return
        added = self._add_godot_messages(messages, T.SOURCE_GODOT_LOG)
        text = T.GODOT_LOG_FOUND.format(count=added) if added else T.GODOT_LOG_EMPTY
        self._status(text, 8000)

    def _add_godot_messages(self, messages: list[GodotMessage], source: str) -> int:
        added = 0
        for message in messages:
            problem = Problem(message.file, message.line, message.message, source)
            if self._problems_panel.add_problem(problem):
                added += 1
        if added:
            self._problems_dock.setVisible(True)
        return added
