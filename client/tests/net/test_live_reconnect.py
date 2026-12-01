"""Saving the administration reconnects the running app, as a restart would."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from admin_sync_helpers import TOKEN, FakeAdmin, _assigned_mission
from pytestqt.qtbot import QtBot

from learnharness_client.admin_sync import AdminSync, SyncResult
from learnharness_client.config import AppSettings
from learnharness_client.domain.profile import StudentProfile
from learnharness_client.domain.project import create_python_project
from learnharness_client.net.http_tutor_client import HttpTutorClient, same_server
from learnharness_client.ui.dialogs.admin_dialog import AdminDialog
from learnharness_client.ui.dialogs.teacher_dialog import TeacherDialog
from learnharness_client.ui.editor import editor_tabs as editor_tabs_module
from learnharness_client.ui.main_window import MainWindow, window_dialogs

OpenWindow = Callable[[str], MainWindow]


@pytest.fixture
def open_window(
    qtbot: QtBot, settings: AppSettings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[OpenWindow]:
    monkeypatch.setattr(editor_tabs_module, "app_data_dir", lambda: tmp_path / "data")
    monkeypatch.setattr(window_dialogs, "unlock_teacher_area", lambda *_args: True)
    profile = StudentProfile.create("Otter", 1)
    settings.save_student_profile(profile)
    windows: list[MainWindow] = []

    def build(url: str) -> MainWindow:
        """Connects like app.main()."""
        token = settings.admin_token if same_server(url, settings.admin_url) else ""
        window = MainWindow(
            settings,
            HttpTutorClient(url, token=token),
            profile,
            server_url=url,
            admin_sync=AdminSync.from_settings(settings),
        )
        qtbot.addWidget(window)
        windows.append(window)
        window.open_project(create_python_project(tmp_path, "Quiz"))
        return window

    yield build
    for window in windows:
        window.connection_monitor.stop()
        window.terminal.shutdown()


def _in_admin_dialog(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch, action: Callable[[AdminDialog], None]
) -> None:
    """Goes through the real teacher area; ``action`` runs while both dialogs are open."""
    monkeypatch.setattr(TeacherDialog, "exec", lambda dialog: dialog._open_admin())
    monkeypatch.setattr(AdminDialog, "exec", action)
    window.show_teacher_area()


def test_saving_starts_the_missing_session_while_the_dialog_is_open(
    qtbot: QtBot,
    admin: tuple[FakeAdmin, str],
    settings: AppSettings,
    open_window: OpenWindow,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state, url = admin
    state.missions = [_assigned_mission("schatz")]
    window = open_window(url)
    with qtbot.waitSignal(window.tutor_client.error, timeout=3_000):
        pass  # no access yet: the server refuses the session
    assert window.session_id is None and window.admin_sync is None

    def save(dialog: AdminDialog) -> None:
        dialog.url.setText(url)
        dialog.token.setText(TOKEN)
        assert dialog.save_and_sync() is SyncResult.OK
        qtbot.waitUntil(lambda: window.session_id == "session-1", timeout=3_000)
        qtbot.waitUntil(
            lambda: window.mission_panel.assigned_titles() == ["Schatzsuche"], timeout=3_000
        )

    _in_admin_dialog(window, monkeypatch, save)
    assert window.admin_sync is not None and window.tutor_client.token == TOKEN

    # Saving again without a change keeps the working session.
    _in_admin_dialog(window, monkeypatch, lambda dialog: dialog.save_and_sync())
    with qtbot.waitSignal(window.tutor_client.health_changed, timeout=3_000):
        window.tutor_client.check_health()
    assert window.session_id == "session-1" and state.sessions == 1


def test_disconnecting_drops_token_session_and_missions(
    qtbot: QtBot,
    admin: tuple[FakeAdmin, str],
    settings: AppSettings,
    open_window: OpenWindow,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state, url = admin
    state.missions = [_assigned_mission("schatz")]
    settings.admin_url, settings.admin_token = url, TOKEN
    assert AdminSync(settings, AdminSync.from_settings(settings).client).sync_at_start()
    window = open_window(url)
    qtbot.waitUntil(lambda: window.session_id == "session-1", timeout=3_000)
    qtbot.waitUntil(lambda: bool(window.mission_panel.assigned_titles()), timeout=3_000)
    window.tutor_panel.set_waiting()

    _in_admin_dialog(window, monkeypatch, lambda dialog: dialog._disconnect())
    assert window.admin_sync is None and window.tutor_client.token == ""
    assert window.session_id is None and window.mission_panel.assigned_titles() == []
    assert not window.tutor_panel.streaming  # nothing keeps waiting for the old answer


def test_another_administration_never_gets_its_token_sent_to_the_learning_server(
    qtbot: QtBot,
    admin: tuple[FakeAdmin, str],
    settings: AppSettings,
    open_window: OpenWindow,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _state, url = admin
    window = open_window("http://127.0.0.1:9")

    def save(dialog: AdminDialog) -> None:
        dialog.url.setText(url)
        dialog.token.setText(TOKEN)
        dialog.save_and_sync()

    _in_admin_dialog(window, monkeypatch, save)
    assert window.admin_sync is not None and window.admin_sync.client.base_url == url
    assert window.tutor_client.token == "" and window.server_url == "http://127.0.0.1:9"


def test_late_session_of_the_old_token_is_ignored(
    qtbot: QtBot, admin: tuple[FakeAdmin, str]
) -> None:
    state, url = admin
    client = HttpTutorClient(url, token=TOKEN)
    started: list[object] = []
    client.session_started.connect(started.append)
    client.start_session("p", "a" * 32, "Otter", 1)
    client.use_token("neu")
    qtbot.waitUntil(lambda: state.sessions == 1, timeout=3_000)
    with qtbot.waitSignal(client.health_changed, timeout=3_000):
        client.check_health()
    qtbot.wait(50)
    assert started == [] and client.session_id is None
