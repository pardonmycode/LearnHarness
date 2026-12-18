"""Write the lock files with hashes that the Docker image and the release build install from.

python tools/lock_dependencies.py      resolves the newest allowed versions again (needs uv)

The ranges stay in the pyproject files; the locks fix exact versions and hashes for Linux and
Windows, so a build installs what was reviewed, not whatever is newest on that day. Run this
when a dependency changes or for updates, and commit the result.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = "3.13"
LOCAL = ["learnharness-protocol", "learnharness-server", "learnharness-client"]

LOCKS = {
    # Server image (server/Dockerfile): runtime dependencies only.
    "server/requirements.lock": ["./protocol", "./server"],
    # Release build (.github/workflows/build.yml): the app and PyInstaller.
    "client/requirements-build.lock": [
        "./protocol",
        "./client",
        "pyinstaller>=6.11,<7",
    ],
    # Python shipped for the children's programs (runtime/ next to the app).
    "client/runtime-requirements.lock": ["-r client/runtime-requirements.txt"],
}


def lock(target: str, requirements: list[str]) -> None:
    # From stdin, so relative paths count from the repository and no temp path lands in the file.
    command = [
        "uv", "pip", "compile", "-",
        "--universal", "--generate-hashes", "--python-version", PYTHON,
        "--no-header", "--quiet", "--output-file", target,
    ]  # fmt: skip
    for name in LOCAL:
        command += ["--no-emit-package", name]
    subprocess.run(
        command, cwd=ROOT, check=True, input="\n".join(requirements) + "\n", text=True
    )
    print("written:", target)


def main() -> int:
    for target, requirements in LOCKS.items():
        lock(target, requirements)
    return 0


if __name__ == "__main__":
    sys.exit(main())
