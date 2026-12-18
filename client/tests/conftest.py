"""Shared test setup: headless Qt with real system fonts, temporary settings and app data."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from PyQt6.QtCore import QSettings

from learnharness_client.config import AppSettings


def _system_font_dir() -> Path | None:
    candidates = [
        Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
        Path("/usr/share/fonts"),
        Path("/System/Library/Fonts"),
    ]
    return next((path for path in candidates if path.is_dir()), None)


# Must run before pytest-qt creates the QApplication. Always offscreen, even if the desktop sets
# its own platform (e.g. "wayland;xcb"): a window manager would change the window sizes.
os.environ["QT_QPA_PLATFORM"] = "offscreen"
_fonts = _system_font_dir()
if _fonts is not None:
    os.environ.setdefault("QT_QPA_FONTDIR", str(_fonts))


@pytest.fixture
def app_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Backups and recovery drafts of the editor go to a temporary folder."""
    from learnharness_client.ui.editor import editor_tabs

    folder = tmp_path / "data"
    monkeypatch.setattr(editor_tabs, "app_data_dir", lambda: folder)
    return folder


@pytest.fixture
def settings(tmp_path: Path) -> AppSettings:
    """App settings in a temporary file instead of the user's registry or ~/.config."""
    app_settings = AppSettings()
    app_settings._settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    return app_settings
