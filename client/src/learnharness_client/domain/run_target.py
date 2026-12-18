"""The programs the terminal may start: a Python script of the project or the Godot game."""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class RunTarget:
    program: str
    arguments: tuple[str, ...]
    working_dir: Path
    project_root: Path
    is_python: bool


def bundled_python() -> Path | None:
    """The Python the packaged app ships in runtime/ (with pygame and ursina), or None.

    The build workflow puts it next to the executable, so children can use pygame and
    ursina without installing anything and without admin rights.
    """
    if not getattr(sys, "frozen", False):
        return None
    runtime = Path(sys.executable).resolve().parent / "runtime"
    program = runtime / "python.exe" if sys.platform == "win32" else runtime / "bin" / "python3"
    return program if program.is_file() else None


def find_python() -> tuple[str, tuple[str, ...]] | None:
    """Program and leading arguments of a Python interpreter, or None."""
    # In the packaged app sys.executable is LearnHarness itself, not Python.
    if not getattr(sys, "frozen", False):
        return sys.executable, ()
    bundled = bundled_python()
    if bundled is not None:
        return str(bundled), ()
    names = ("py", "python", "python3") if sys.platform == "win32" else ("python3", "python")
    for name in names:
        found = shutil.which(name)
        if found:
            return found, ("-3",) if name == "py" else ()
    return None
