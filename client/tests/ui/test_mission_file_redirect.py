"""The server names the script a wish belongs in: the app opens or creates it and asks again."""

from __future__ import annotations

from pathlib import Path

import pytest
from learnharness_protocol import StudentMessage
from PyQt6.QtCore import QSettings
from pytest import MonkeyPatch
from pytestqt.qtbot import QtBot

from learnharness_client.config import AppSettings
from learnharness_client.domain.profile import StudentProfile
from learnharness_client.domain.project import create_python_project
from learnharness_client.net.fake_tutor_client import FakeTutorClient
from learnharness_client.net.tutor_client import ClientError
from learnharness_client.texts import T
from learnharness_client.ui.editor import editor_tabs as editor_tabs_module
from learnharness_client.ui.main_window import MainWindow


@pytest.fixture
def window(qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch) -> MainWindow:
    monkeypatch.setattr(editor_tabs_module, "app_data_dir", lambda: tmp_path / "data")
    settings = AppSettings()
    settings._settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    profile = StudentProfile.create("Fuchs", 1)
    settings.save_student_profile(profile)
    main = MainWindow(settings, FakeTutorClient(delay_ms=1), profile, server_url="fake")
    qtbot.addWidget(main)
    main.open_project(create_python_project(tmp_path, "Spiel"))
    main.session_id = "s"
    return main


def _sent(window: MainWindow) -> list[StudentMessage]:
    sent: list[StudentMessage] = []
    window.tutor_client.send_message = sent.append  # type: ignore[method-assign]
    window.shown = []  # type: ignore[attr-defined]
    window.mission_panel.show_error = window.shown.append  # type: ignore[attr-defined,method-assign]
    return sent


def _redirect(code: str, file: str) -> ClientError:
    return ClientError("Lege die Datei an.", code, file=file)


def test_new_module_is_created_with_packages_and_the_wish_sent_again(
    window: MainWindow,
) -> None:
    sent = _sent(window)
    window.request_mission("Münzen sollen Punkte geben")
    assert sent[-1].file == "main.py"

    window._client_error(_redirect("create_file", "game/logic/coin.py"))

    root = window.project.root
    assert (root / "game" / "logic" / "coin.py").read_text(encoding="utf-8") == ""
    assert (root / "game" / "__init__.py").is_file()
    assert (root / "game" / "logic" / "__init__.py").is_file()
    assert len(sent) == 2 and sent[-1].file == "game/logic/coin.py"
    assert sent[-1].message == "Münzen sollen Punkte geben"
    assert "game/logic/coin.py" in sent[-1].project_files
    assert window.shown == []  # type: ignore[attr-defined]


def test_existing_module_is_opened_and_a_second_redirect_is_not_followed_again(
    window: MainWindow,
) -> None:
    root = window.project.root
    (root / "game").mkdir()
    (root / "game" / "world.py").write_text("class World:\n    pass\n", encoding="utf-8")
    sent = _sent(window)
    window.request_mission("Gegner")

    window._client_error(_redirect("open_other_file", "game/world.py"))
    assert len(sent) == 2 and sent[-1].file == "game/world.py"
    assert not (root / "game" / "__init__.py").exists()

    window._client_error(_redirect("open_other_file", "main.py"))
    assert len(sent) == 2
    assert window.editor_tabs.current_document().path.name == "main.py"
    assert window.shown == [T.MISSION_FILE_READY.format(file="main.py")]  # type: ignore[attr-defined]


@pytest.mark.parametrize("file", ["../draussen.py", "notes.txt", "game/fehlt.py"])
def test_bad_or_missing_files_only_show_the_text(window: MainWindow, file: str) -> None:
    sent = _sent(window)
    window.request_mission("Gegner")
    window._client_error(_redirect("open_other_file", file))
    assert len(sent) == 1
    assert window.shown == ["Lege die Datei an."]  # type: ignore[attr-defined]
    assert not (window.project.root.parent / "draussen.py").exists()
