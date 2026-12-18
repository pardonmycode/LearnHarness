"""Builds a main window with the offline helper for the UI tests."""

from __future__ import annotations

from pytestqt.qtbot import QtBot

from learnharness_client.config import AppSettings
from learnharness_client.domain.profile import StudentProfile
from learnharness_client.net.fake_tutor_client import FakeTutorClient
from learnharness_client.ui.main_window import MainWindow


def new_window(
    qtbot: QtBot, settings: AppSettings, client: FakeTutorClient | None = None
) -> MainWindow:
    """A window for the child „Fuchs“ (level 1); the caller opens the project."""
    profile = StudentProfile.create("Fuchs", 1)
    settings.save_student_profile(profile)
    window = MainWindow(settings, client or FakeTutorClient(delay_ms=1), profile, server_url="fake")
    qtbot.addWidget(window)
    return window
