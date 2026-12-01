"""Dialogs opened from the main window."""

from __future__ import annotations

from learnharness_protocol import MissionList
from PyQt6.QtCore import QByteArray
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QMessageBox, QSplitter

from learnharness_client import design
from learnharness_client.admin_sync import AdminSync
from learnharness_client.net.http_tutor_client import HttpTutorClient
from learnharness_client.net.http_tutor_client.helpers import same_server
from learnharness_client.net.tutor_client import ClientError

from ...texts import T
from ..dialogs.backup_dialog import BackupDialog
from ..dialogs.changes_dialog import ChangesDialog
from ..dialogs.settings_dialog import SettingsDialog
from ..dialogs.teacher_dialog import TeacherDialog, unlock_teacher_area
from ..dialogs.tutorial_dialog import TutorialDialog
from ..panels.diagnostics_panel import DiagnosticsPanel


class WindowDialogs:
    """Settings, teacher area, versions, tutorial and the saved window layout."""

    def _restore_window_state(self) -> None:
        geometry = self.settings.value("window/geometry")
        state = self.settings.value("window/state")
        if isinstance(geometry, QByteArray):
            self.restoreGeometry(geometry)
        if isinstance(state, QByteArray):
            self.restoreState(state)
        for key, splitter in self._saved_splitters():
            sizes = self.settings.value(key)
            if isinstance(sizes, list) and len(sizes) == splitter.count():
                splitter.setSizes([int(size) for size in sizes])
            elif splitter is self.splitter:
                tabs = round(self.width() * design.LEARNING_TABS_SHARE)
                splitter.setSizes([self.width() - tabs, tabs])

    def _saved_splitters(self) -> tuple[tuple[str, QSplitter], ...]:
        return (
            ("window/main_splitter_v2", self.splitter),
            ("window/code_splitter", self.code_splitter),
            ("window/work_splitter", self.work_splitter),
            ("window/side_splitter", self.side_splitter),
        )

    def open_relative_file(self, relative: str) -> None:
        if self.project:
            self.editor_tabs.open_file(self.project.root / relative)

    def open_problem(self, relative: str, line: int) -> None:
        self.open_relative_file(relative)
        self.editor_tabs.goto_line(line)

    def show_diagnostics(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(T.DIAGNOSTICS)
        dialog.resize(*design.LOG_DIALOG_SIZE)
        layout = QHBoxLayout(dialog)
        panel = DiagnosticsPanel(self.server_url)
        panel.server.setText(self.diagnostics.server.text())
        panel.model.setText(self.diagnostics.model.text())
        panel.session.setText(self.diagnostics.session.text())
        panel.latency.setText(self.diagnostics.latency.text())
        panel.last_error.setText(self.diagnostics.last_error.text())
        layout.addWidget(panel)
        dialog.exec()

    def show_settings(self) -> None:
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec():
            # Autosave and the changes view apply immediately; the rest after a restart.
            self.learn_agent_panel.changes_toggle.setChecked(self.settings.show_agent_changes)
            QMessageBox.information(self, T.SETTINGS_SAVED_TITLE, T.SETTINGS_SAVED)

    def _set_show_changes(self, enabled: bool) -> None:
        self.settings.show_agent_changes = enabled

    def _generated_file_applied(self, file_name: str, old: str, new: str) -> None:
        if self.settings.show_agent_changes and old != new:
            ChangesDialog(file_name, old, new, self).exec()

    def show_teacher_area(self) -> None:
        if not unlock_teacher_area(self.settings, self):
            return
        dialog = TeacherDialog(
            self.settings,
            self.student_profile.profile_id,
            self,
            server_url=self.server_url,
            cli_server_url=self.cli_server_url,
        )
        dialog.level_changed.connect(self._teacher_level_changed)
        dialog.connection_changed.connect(self._connection_changed)
        dialog.exec()

    def _connection_changed(self) -> None:
        """The administration was saved or disconnected: same state as after a restart."""
        if self.admin_sync is not None:
            self.admin_sync.client.progress_received.disconnect(self._progress_received)
        self.admin_sync = AdminSync.from_settings(self.settings)
        self._connect_admin_sync()
        profile_id = self.student_profile.profile_id
        self._teacher_level_changed(
            profile_id, self.settings.max_unlocked_learning_level(profile_id)
        )
        if self.admin_sync is not None:
            self.admin_sync.fetch_progress(profile_id)
        self._use_device_token()

    def _connect_admin_sync(self) -> None:
        sync = self.admin_sync
        if sync is None:
            self.mission_panel.set_assigned(MissionList())
            return

        def show_missions(listing: MissionList) -> None:
            if sync is self.admin_sync:  # not a late answer from the previous server
                self.mission_panel.set_assigned(listing)

        sync.client.progress_received.connect(self._progress_received)
        # The copy on this PC first (offline), then the current list from the server.
        profile_id = self.student_profile.profile_id
        show_missions(sync.cached_missions(profile_id))
        sync.fetch_missions(profile_id, show_missions)

    def _use_device_token(self) -> None:
        """The learning helper uses the new access and gets the session it may be missing."""
        client = self.tutor_client
        if not isinstance(client, HttpTutorClient):
            return
        # Only the administration itself may see the token (see same_server()).
        same = same_server(self.server_url, self.settings.admin_url)
        token = self.settings.admin_token.strip() if same else ""
        if token != client.token:
            client.use_token(token)
            self.session_id = None
            self.diagnostics.set_session(None)
            if (
                self._response_owner is not None
                or self._awaiting_learn_response
                or self.learn_round_active
                or self.tutor_panel.streaming
            ):
                # The answer will not come any more; no panel may keep waiting for it.
                self._client_error(ClientError(T.NET_CONNECTION_LOST, "reconnected"))
        if self.session_id is None:
            self._start_session()
        client.check_health()

    def _teacher_level_changed(self, profile_id: str, level: int) -> None:
        if profile_id == self.student_profile.profile_id:
            self.learn_agent_panel.set_max_unlocked(level)

    def show_older_versions(self) -> None:
        document = self.editor_tabs.current_document()
        if document is None:
            QMessageBox.information(self, T.OLDER_VERSIONS, T.OPEN_FILE_FIRST)
            return
        backups = self.editor_tabs.backups_for_current()
        if not backups:
            QMessageBox.information(
                self, T.OLDER_VERSIONS, T.NO_BACKUPS.format(file=document.path.name)
            )
            return
        dialog = BackupDialog(document.path.name, backups, self)
        if (
            dialog.exec()
            and dialog.restored_text is not None
            and self.editor_tabs.restore_into_current(dialog.restored_text)
        ):
            self.statusBar().showMessage(T.VERSION_RESTORED.format(file=document.path.name), 8000)

    def show_tutorial(self) -> None:
        TutorialDialog(self).exec()
        self.settings.mark_tutorial_seen(self.student_profile.profile_id)

    def show_tutorial_once(self) -> None:
        if not self.settings.tutorial_seen(self.student_profile.profile_id):
            self.show_tutorial()
