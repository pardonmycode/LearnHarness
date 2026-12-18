"""Layer rules: the harness is pure rules over protocol data, without Django or the database."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

HARNESS = Path(__file__).parents[1] / "tutor" / "harness"
FORBIDDEN = ("django", "children", "tutor.models", "tutor.engine", "tutor.providers")


def _imports(path: Path) -> list[str]:
    names: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            relative = "tutor." if node.level >= 2 else ""
            names.append(relative + (node.module or ""))
    return names


@pytest.mark.parametrize("path", sorted(HARNESS.glob("*.py")), ids=lambda path: path.name)
def test_harness_imports_no_django_and_no_other_server_layer(path: Path) -> None:
    bad = [name for name in _imports(path) if name.startswith(FORBIDDEN)]
    assert bad == [], f"{path.name} imports {bad}"
