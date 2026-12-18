from __future__ import annotations

import sys
from pathlib import Path

import pytest

from learnharness_client.domain import run_target
from learnharness_client.domain.run_target import bundled_python, find_python


def _packaged_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "LearnHarness"))
    return tmp_path / "runtime"


def _runtime_python(runtime: Path) -> Path:
    program = runtime / "python.exe" if sys.platform == "win32" else runtime / "bin" / "python3"
    program.parent.mkdir(parents=True)
    program.write_text("")
    return program


def test_development_uses_own_interpreter() -> None:
    assert bundled_python() is None
    assert find_python() == (sys.executable, ())


def test_packaged_app_prefers_bundled_python(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    program = _runtime_python(_packaged_app(tmp_path, monkeypatch))
    monkeypatch.setattr(run_target.shutil, "which", lambda name: "/usr/bin/python3")
    assert find_python() == (str(program.resolve()), ())


def test_packaged_app_without_runtime_falls_back_to_system(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _packaged_app(tmp_path, monkeypatch)
    monkeypatch.setattr(run_target.shutil, "which", lambda name: f"/usr/bin/{name}")
    program, _ = find_python() or ("", ())
    assert program.startswith("/usr/bin/")
