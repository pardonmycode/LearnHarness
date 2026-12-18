"""Checks scene changes from the AI and plays them through on the node list."""

from __future__ import annotations

import re
from typing import Any

from learnharness_protocol import (
    AddNode,
    SceneChange,
    SceneContext,
    SceneEdit,
    SetProperty,
)
from learnharness_protocol.scenes import MAX_SCENE_CHANGES
from pydantic import TypeAdapter, ValidationError

from .errors import HarnessRejected
from .scene_code import check_code_uses_scene, check_loaded_files
from .scene_replay import node_path, replay_problem

_FIELDS = {
    "add_node": ("parent", "name", "type"),
    "set_property": ("node", "property", "value"),
    "remove_node": ("node",),
    "connect": ("signal", "from", "to", "method"),
    "disconnect": ("signal", "from", "to", "method"),
}
_RENAMED = {"from": "from_node", "to": "to_node"}
_ADAPTER: TypeAdapter[SceneChange] = TypeAdapter(SceneChange)


def parse_scene_changes(items: Any) -> list[SceneChange]:
    """The AI's flat entries as protocol changes; empty fields are left out."""
    if not isinstance(items, list):
        return []
    if len(items) > MAX_SCENE_CHANGES:
        raise HarnessRejected(f"Mehr als {MAX_SCENE_CHANGES} Szenenänderungen")
    changes: list[SceneChange] = []
    for item in items:
        op = str(item.get("op", "")) if isinstance(item, dict) else ""
        if op not in _FIELDS:
            raise HarnessRejected(f"Unbekannte Szenenänderung „{op}“")
        data = {_RENAMED.get(key, key): str(item.get(key, "")).strip() for key in _FIELDS[op]}
        try:
            changes.append(_ADAPTER.validate_python({"op": op, **data}))
        except ValidationError as exc:
            problem = exc.errors()[0].get("msg", "ungültig")
            raise HarnessRejected(f"Szenenänderung {op} abgelehnt: {problem}") from exc
    return changes


def check_scene_changes(scene: SceneContext, changes: list[SceneChange], code: str) -> str | None:
    """Plays the changes through on the node list; a reason if one does not fit."""
    return replay_problem(scene, changes, code) or _new_nodes_work(changes, code)


def _new_nodes_work(changes: list[SceneChange], code: str) -> str | None:
    """A new Timer that never starts or a shape without a form would silently do nothing."""
    values = {
        (change.node, change.property): change.value
        for change in changes
        if isinstance(change, SetProperty)
    }
    for change in changes:
        if not isinstance(change, AddNode):
            continue
        path = node_path(change)
        if change.type == "Timer":
            started = re.search(rf"\b{re.escape(change.name)}\.start\(", code) is not None
            if values.get((path, "autostart")) != "true" and not started:
                return f"Timer {path} startet nie (autostart = true oder start() fehlt)"
        if (
            change.type in ("CollisionShape2D", "CollisionShape3D")
            and (path, "shape") not in values
        ):
            return f"{change.type} {path} hat keine Form (shape fehlt)"
    return None


def checked_scene_changes(
    scene: SceneContext | None,
    actions: list[str],
    files: list[str],
    items: Any,
    before: str,
    after: str,
) -> list[SceneChange]:
    """The scene changes of an exercise, after every check; HarnessRejected otherwise."""
    changes = parse_scene_changes(items) if scene is not None else []
    reason = check_scene_changes(scene, changes, after) if scene is not None else None
    reason = reason or check_code_uses_scene(scene, actions, changes, before, after)
    reason = reason or check_loaded_files(files, before, after)
    if reason:
        raise HarnessRejected(f"Code passt nicht zu Szene oder Projekt: {reason}")
    return changes


def scene_preview(scene: SceneContext | None, changes: list[SceneChange]) -> SceneEdit | None:
    """Shown before the answer: which nodes and signals the scene will get."""
    if scene is None or not changes:
        return None
    return SceneEdit(path=scene.path, changes=changes, explanation=SCENE_EXPLANATION)


SCENE_EXPLANATION = "Neue Knoten und Signale für deine Szene."
