"""Writes a file completely or not at all: a temporary file next to it replaces it at the end."""

from __future__ import annotations

import contextlib
import os
import shutil
import tempfile
from pathlib import Path


class AtomicWriteError(OSError):
    """The step that failed: "open", "write" or "commit"."""

    def __init__(self, step: str) -> None:
        super().__init__(step)
        self.step = step


def write_atomic(path: Path, data: bytes) -> None:
    """Readers see the old or the new content, never half a file; permissions stay."""
    try:
        handle, temporary = tempfile.mkstemp(
            dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
        )
    except OSError as exc:
        raise AtomicWriteError("open") from exc
    try:
        with os.fdopen(handle, "wb") as file:
            try:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            except OSError as exc:
                raise AtomicWriteError("write") from exc
        if path.exists():
            shutil.copymode(path, temporary)
        try:
            os.replace(temporary, path)
        except OSError as exc:
            raise AtomicWriteError("commit") from exc
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temporary)
        raise
