"""Application startup, logging, and last-resort recovery."""

from __future__ import annotations

import argparse
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

from PyQt6.QtCore import QCoreApplication, QTimer
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

from learnharness_client.admin_sync import AdminSync, SyncResult
from learnharness_client.config import AppSettings, app_data_dir
from learnharness_client.domain.project import Project
from learnharness_client.godot.project_list import known_godot_projects
from learnharness_client.net.fake_tutor_client import FakeTutorClient
from learnharness_client.net.http_tutor_client import HttpTutorClient, same_server
from learnharness_client.net.http_tutor_client.helpers import normalize_server_url
from learnharness_client.ui.dialogs.first_start_dialog import FirstStartDialog
from learnharness_client.ui.dialogs.login_dialog import LoginDialog
from learnharness_client.ui.main_window import MainWindow
from learnharness_client.ui.project_picker import choose_project
from learnharness_client.ui.theme import apply_theme

from .texts import T

LOG = logging.getLogger(__name__)


def configure_logging() -> Path:
    log_dir = app_data_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "learnharness.log"
    handler = RotatingFileHandler(
        log_path,
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    return log_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="LearnHarness learning client")
    parser.add_argument("--project", type=Path, help="Godot or Python project to open")
    parser.add_argument(
        "--server",
        type=normalize_server_url,
        help="Server base URL, also prefilled in the administration dialog",
    )
    parser.add_argument(
        "--fake-server",
        action="store_true",
        help="Use the built-in pedagogical fake server",
    )
    return parser


def _offer_known_projects(window: MainWindow, known: list[Path]) -> None:
    project = choose_project(window, recent=window.settings.recent_projects, known=known)
    if project is not None:
        window.open_project(project)


def build_tutor_client(
    args: argparse.Namespace, settings: AppSettings
) -> tuple[FakeTutorClient | HttpTutorClient, str]:
    """The tutor the window talks to, and the server URL it uses."""
    server_url = args.server or settings.server_url
    if args.fake_server or (args.server is None and settings.use_fake_server):
        return FakeTutorClient(), server_url
    # The built-in learning server of the administration needs the device token as well.
    token = settings.admin_token if same_server(server_url, settings.admin_url) else ""
    return HttpTutorClient(server_url, token=token), server_url


def install_crash_hook(window: MainWindow) -> None:
    """Unhandled errors save recovery drafts and tell the child before the app ends."""
    previous_hook = sys.excepthook

    def exception_hook(
        exc_type: type[BaseException],
        exc_value: BaseException,
        traceback: TracebackType | None,
    ) -> None:
        LOG.critical(
            "Unhandled exception: %s", exc_type.__name__, exc_info=(exc_type, exc_value, traceback)
        )
        try:
            window.editor_tabs.write_recovery_drafts()
            QMessageBox.critical(window, T.CRASH_TITLE, T.CRASH)
        finally:
            previous_hook(exc_type, exc_value, traceback)

    sys.excepthook = exception_hook


def open_start_project(window: MainWindow, project: Path | None) -> None:
    """The project from the command line, else the last one, so children land in their game."""
    if project:
        try:
            window.open_project(Project.open(project))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(window, T.PROJECT_NOT_OPENED, str(exc))
        return
    for recent in window.settings.recent_projects:
        try:
            window.open_project(Project.open(recent))
            return
        except (OSError, ValueError):
            continue


def after_show(window: MainWindow, sync_result: SyncResult) -> None:
    status = window.statusBar()
    if status is not None and sync_result in (SyncResult.OFFLINE, SyncResult.UNAUTHORIZED):
        status.showMessage(T.ADMIN_START_OFFLINE, 15_000)
    if window.project is None:
        known = known_godot_projects()
        if known:
            # First start: suggest the projects Godot already knows instead of a folder dialog.
            QTimer.singleShot(0, lambda: _offer_known_projects(window, known))
    QTimer.singleShot(300, window.show_tutorial_once)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    QCoreApplication.setOrganizationName("LearnHarness")
    QCoreApplication.setApplicationName("LearnHarnessClient")
    app = QApplication(sys.argv[:1])
    settings = AppSettings()
    apply_theme(app, settings.font_size, settings.theme)
    configure_logging()

    if not settings.first_start_done and not (args.server or args.fake_server):
        FirstStartDialog(settings).exec()

    # Central administration (optional): take over profiles and levels before the login.
    admin_sync = AdminSync.from_settings(settings)
    sync_result = admin_sync.sync_at_start() if admin_sync else SyncResult.DISABLED

    login = LoginDialog(settings)
    if login.exec() != QDialog.DialogCode.Accepted or login.selected_profile is None:
        return 0
    if admin_sync is not None:
        admin_sync.register(login.selected_profile)  # harmless if the server already knows it

    tutor_client, server_url = build_tutor_client(args, settings)
    window = MainWindow(
        settings,
        tutor_client,
        login.selected_profile,
        server_url=server_url,
        cli_server_url=args.server or "",
        admin_sync=admin_sync,
    )
    install_crash_hook(window)
    open_start_project(window, args.project)
    window.show()
    after_show(window, sync_result)
    return app.exec()
