"""Shared helpers for the tests of the Projekt tab."""

from __future__ import annotations

from pathlib import Path

from learnharness_protocol import StudentMessage
from pytestqt.qtbot import QtBot
from window_helpers import new_window

from learnharness_client.config import AppSettings
from learnharness_client.domain.project import create_python_project
from learnharness_client.ui.main_window import MainWindow


def make_window(qtbot: QtBot, tmp_path: Path, settings: AppSettings) -> MainWindow:
    """Needs the app_data fixture, so backups stay in the temporary folder."""
    main = new_window(qtbot, settings)
    main.show()
    main.open_project(create_python_project(tmp_path, "Quiz"))
    qtbot.waitUntil(lambda: main.session_id is not None)
    return main


def _record(window: MainWindow) -> list[StudentMessage]:
    sent: list[StudentMessage] = []
    original = window.tutor_client.send_message
    window.tutor_client.send_message = lambda message: (sent.append(message), original(message))
    return sent


def _ask(qtbot: QtBot, window: MainWindow) -> None:
    panel = window.project_panel
    panel.description.setPlainText("Ein Mathe-Quiz")
    panel.plan_button.click()
    qtbot.waitUntil(lambda: bool(panel.plan.question))


def _answer(qtbot: QtBot, window: MainWindow, text: str) -> None:
    panel = window.project_panel
    count = len(panel.plan.turns)
    panel.reply.setText(text)
    panel.reply_button.click()
    qtbot.waitUntil(lambda: len(panel.plan.turns) == count + 1)
