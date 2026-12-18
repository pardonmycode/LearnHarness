"""Keeps a Python game in modules: logic without drawing, and new code in the right file."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import PurePosixPath
from typing import Any

from .errors import HarnessRejected

# Libraries that draw, play sound or read keys. Code in a logic/ folder never imports them.
FRONTEND_MODULES = frozenset(
    {"arcade", "panda3d", "pgzero", "pgzrun", "pygame", "pyglet", "tkinter", "turtle", "ursina"}
)
LOGIC_FOLDER = "logic"

_IMPORT = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+(?:\s*,\s*[\w.]+)*))")
_PART = re.compile(r"[a-z_][a-z0-9_]*")
# A file named like one of these hides the real module from every import in the project.
_TAKEN_NAMES = frozenset(sys.stdlib_module_names) | FRONTEND_MODULES | {"numpy", "pymunk", "pytmx"}

MISSION_PYTHON_FILES_NOTE = """Python-Projekt: <dateien> nennt die .py-Dateien des Projekts.
Neuer Code kommt in die Datei, in die er laut Aufbau gehört, nicht einfach in die offene Datei.
Gehört der ganze nächste Baustein in eine andere Datei (Spielregeln zum Beispiel nach
game/logic/, Zeichnen und Tasten nach game/view/), trage deren Pfad in "open_file" ein. Gibt es
die Datei noch nicht, nenne den Pfad aus dem Bauplan, das Kind legt sie dann an. In beiden Fällen
gibt es keinen Plan, und die übrigen Felder werden nicht beachtet. Sonst bleibt "open_file" leer.
Wird die Datei aus der Zeile „Datei:“ lang (über 150 Zeilen) oder mischt sie Spielregeln mit
Zeichnen, plane Neues in einer passenden anderen Datei."""

REVIEW_PYTHON_NOTE = """Python-Projekt: Prüfe auch den Aufbau. Mischt die Datei Spielregeln mit
Zeichnen oder Tasten, oder ist sie sehr lang geworden, nenne das als einen deiner Punkte und
schlage einen kleinen Umzug vor: welcher Teil (zum Beispiel eine Klasse) in welche Datei unter
<dateien> oder aus dem Bauplan gehört und wie das Kind ihn dort importiert."""

OTHER_PYTHON_FILE = "Das gehört in {file}. Öffne diese Datei und frag dort noch einmal."
NEW_PYTHON_FILE = (
    "Das gehört in eine neue Datei {file}. Lege sie mit „Neues Skript“ an (genau dieser Name "
    "mit Ordnern), öffne sie und frag dort noch einmal."
)


def is_logic_file(path: str | None) -> bool:
    """True for a file inside a logic/ folder, e.g. game/logic/player.py."""
    parts = PurePosixPath((path or "").replace("\\", "/").casefold()).parts
    return LOGIC_FOLDER in parts[:-1]


def frontend_imports(code: str, first_line: int = 1) -> list[tuple[int, str]]:
    """(line, module) of every import of a drawing or input library."""
    found: list[tuple[int, str]] = []
    try:
        tree = ast.parse(code)
    except SyntaxError:
        # A half-written file still shows its imports line by line.
        for number, line in enumerate(code.splitlines(), start=first_line):
            match = _IMPORT.match(line)
            if match:
                names = match.group(1) or match.group(2)
                found += [(number, name) for name in _frontend(names.split(","))]
        return found
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module]
        else:
            continue
        found += [(node.lineno + first_line - 1, name) for name in _frontend(names)]
    return sorted(found)


def _frontend(names: list[str]) -> list[str]:
    roots = [name.strip().split(".")[0] for name in names]
    return [root for root in roots if root in FRONTEND_MODULES]


def check_logic_code(path: str | None, before: str, after: str) -> str | None:
    """A reason when new code in a logic/ file starts to draw or read keys."""
    if not is_logic_file(path):
        return None
    old = {module for _, module in frontend_imports(before)}
    new = sorted({module for _, module in frontend_imports(after)} - old)
    if new:
        return (
            f"{path} gehört zur Spiellogik und darf {', '.join(new)} nicht importieren. "
            "Zeichnen und Tasten gehören nach view/"
        )
    return None


def logic_findings(path: str | None, code: str, first_line: int = 1) -> list[tuple[str, int]]:
    """Findings for the review: a logic file that draws or reads keys."""
    if not is_logic_file(path):
        return []
    return [
        (
            f"Diese Datei ist Spiellogik, importiert aber {module}. Zeichnen und Tasten "
            "gehören in eine Datei unter view/, die Logik rechnet nur mit Daten.",
            line,
        )
        for line, module in frontend_imports(code, first_line)
    ]


def check_python_open_file(
    value: Any, files: list[str], current: str | None
) -> tuple[str, bool] | None:
    """The other module a mission belongs in and whether it exists yet, or None."""
    path = str(value or "").strip().replace("\\", "/").lstrip("./").lstrip("/")
    if not path:
        return None
    known = {item.casefold(): item for item in files}
    folded = path.casefold()
    if folded == (current or "").casefold():
        raise HarnessRejected('"open_file" muss eine andere Datei sein oder leer')
    if folded in known:
        return known[folded], True
    parts = folded.removesuffix(".py").split("/")
    if (
        not folded.endswith(".py")
        or not all(_PART.fullmatch(part) for part in parts)
        or len(parts) > 4
    ):
        raise HarnessRejected(
            '"open_file" braucht einen Pfad wie game/logic/player.py: klein_mit_unterstrich, '
            "ohne Leerzeichen, endet auf .py"
        )
    if parts[-1] in _TAKEN_NAMES or parts[0] in _TAKEN_NAMES:
        raise HarnessRejected(
            f'"open_file" {path} heißt wie ein Python-Modul und würde es verdecken'
        )
    return path, False
