"""Write docs/DATEIEN_*.md from the first docstring line of every Python file.

python tools/file_lists.py          rewrites the lists
python tools/file_lists.py --check  fails if a list is out of date (used in CI)
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SKIP = {"migrations", "__pycache__", "fixtures", "dist", "build"}

LISTS = {
    "DATEIEN_CLIENT.md": (
        "Dateien: Client",
        "Die App auf dem Rechner des Kindes.",
        ["client/src/learnharness_client"],
    ),
    "DATEIEN_SERVER.md": (
        "Dateien: Server",
        "Lernserver und zentrale Verwaltung.",
        [
            "server/manage.py",
            "server/children",
            "server/learnharness_server",
            "server/tutor",
        ],
    ),
    "DATEIEN_PROTOKOLL.md": (
        "Dateien: Protokoll",
        "Das gemeinsame Paket von Client und Server.",
        ["protocol/src/learnharness_protocol"],
    ),
    "DATEIEN_TESTS.md": (
        "Dateien: Tests",
        "Alle Testdateien.",
        ["client/tests", "protocol/tests", "server/tests"],
    ),
}


def summary(path: Path) -> str:
    """The first line of the module docstring, or nothing."""
    doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8")))
    return doc.strip().splitlines()[0].replace("|", "\\|") if doc else ""


def python_files(root: str) -> list[Path]:
    start = ROOT / root
    if start.is_file():
        return [start]
    return [
        path
        for path in start.rglob("*.py")
        if not SKIP & set(path.relative_to(ROOT).parts)
    ]


def render(title: str, intro: str, roots: list[str]) -> str:
    folders: dict[str, list[Path]] = {}
    for root in roots:
        for path in python_files(root):
            folders.setdefault(
                path.parent.relative_to(ROOT).as_posix() + "/", []
            ).append(path)
    lines = [
        f"# {title}",
        "",
        f"{intro} Die Beschreibung ist jeweils der Kopfkommentar der Datei.",
        "Erzeugt von `tools/file_lists.py`; bitte nicht von Hand ändern.",
        "",
        "[← Zur Übersicht](README.md)",
    ]
    for folder in sorted(folders):
        described = [(summary(path), path) for path in folders[folder]]
        # Files with a description first, then the rest, each alphabetically.
        described.sort(key=lambda item: (not item[0], item[1].name))
        lines += ["", f"## `{folder}`", "", "| Datei | Inhalt |", "|---|---|"]
        for text, path in described:
            link = "../" + path.relative_to(ROOT).as_posix()
            lines.append(f"| [{path.name}]({link}) | {text} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    stale = []
    for name, (title, intro, roots) in LISTS.items():
        target = DOCS / name
        text = render(title, intro, roots)
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if text == current:
            continue
        stale.append(name)
        if "--check" not in argv:
            target.write_text(text, encoding="utf-8")
    if stale and "--check" in argv:
        print(
            "Veraltet, bitte `python tools/file_lists.py` ausführen:", ", ".join(stale)
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
