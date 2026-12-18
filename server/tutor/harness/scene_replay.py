"""Plays scene changes from the AI through on the node list, one rule per kind of change."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from learnharness_protocol import (
    AddNode,
    ConnectSignal,
    DisconnectSignal,
    RemoveNode,
    SceneChange,
    SceneContext,
    SetProperty,
)

from .scene_code import inside, method_defined

# Signals of common nodes: a wrong name would only show up as an error in Godot.
_COMMON = {"ready", "tree_entered", "tree_exited", "visibility_changed"}
_AREA = {"body_entered", "body_exited", "area_entered", "area_exited", "input_event"}
_AREA |= {"mouse_entered", "mouse_exited"}
_BUTTON = {"pressed", "toggled", "button_down", "button_up", "mouse_entered", "mouse_exited"}
SIGNALS: dict[str, set[str]] = {
    "Timer": {"timeout"},
    "Button": _BUTTON,
    "CheckBox": _BUTTON,
    "Area2D": _AREA,
    "Area3D": _AREA,
    "VisibleOnScreenNotifier2D": {"screen_entered", "screen_exited"},
    "AnimationPlayer": {"animation_finished", "animation_started"},
    "AnimatedSprite2D": {"animation_finished", "animation_looped", "frame_changed"},
    "LineEdit": {"text_changed", "text_submitted"},
    "AudioStreamPlayer": {"finished"},
    "AudioStreamPlayer2D": {"finished"},
}

Link = tuple[str, str, str, str]


def node_path(change: AddNode) -> str:
    return change.name if change.parent == "." else f"{change.parent}/{change.name}"


def _link(change: ConnectSignal | DisconnectSignal) -> Link:
    return (change.signal, change.from_node, change.to_node, change.method)


@dataclass
class SceneReplay:
    """The scene as it would look after the changes so far."""

    scene: SceneContext
    code: str
    types: dict[str, str]
    instances: set[str]
    shapes: dict[str, dict[str, str]]
    links: set[Link]

    @classmethod
    def start(cls, scene: SceneContext, code: str) -> SceneReplay:
        return cls(
            scene=scene,
            code=code,
            types={node.path: node.type for node in scene.nodes},
            instances={node.path for node in scene.nodes if node.instance},
            shapes={node.path: node.properties for node in scene.nodes},
            links={_link_of(connection) for connection in scene.connections},
        )

    def add_node(self, change: AddNode) -> str | None:
        path = node_path(change)
        if change.parent not in self.types:
            return f"Elternknoten {change.parent} gibt es nicht"
        if change.parent in self.instances:
            return f"In die Instanz {change.parent} kommen keine neuen Knoten"
        if path in self.types:
            return f"Knoten {path} gibt es schon"
        self.types[path] = change.type
        return None

    def set_property(self, change: SetProperty) -> str | None:
        if change.node not in self.types:
            return f"Knoten {change.node} gibt es nicht"
        if change.property == "shape" and "shape" in self.shapes.get(change.node, {}):
            return f"Knoten {change.node} hat schon eine Form; die bleibt unverändert"
        return None

    def remove_node(self, change: RemoveNode) -> str | None:
        if change.node not in self.types or inside(self.scene.script_node, change.node):
            return f"Knoten {change.node} darf nicht entfernt werden"
        self.types = {p: t for p, t in self.types.items() if not inside(p, change.node)}
        self.links = {
            link
            for link in self.links
            if not any(inside(end, change.node) for end in (link[1], link[2]))
        }
        return None

    def disconnect(self, change: DisconnectSignal) -> str | None:
        if _link(change) not in self.links:
            return "Diese Signalverbindung gibt es nicht"
        self.links.discard(_link(change))
        return None

    def connect(self, change: ConnectSignal) -> str | None:
        for end in (change.from_node, change.to_node):
            if end not in self.types:
                return f"Knoten {end} gibt es nicht"
        source = self.types[change.from_node]
        known = SIGNALS.get(source)
        if known is not None and change.signal not in known | _COMMON:
            return f"{source} hat kein Signal {change.signal}"
        if _link(change) in self.links:
            return "Signal ist schon verbunden"
        if change.to_node == self.scene.script_node and not method_defined(
            self.code, change.method
        ):
            return f"func {change.method}() fehlt im Code"
        self.links.add(_link(change))
        return None


def _link_of(connection: Any) -> Link:
    return (connection.signal, connection.from_node, connection.to_node, connection.method)


_STEPS: dict[type, Callable[[SceneReplay, Any], str | None]] = {
    AddNode: SceneReplay.add_node,
    SetProperty: SceneReplay.set_property,
    RemoveNode: SceneReplay.remove_node,
    ConnectSignal: SceneReplay.connect,
    DisconnectSignal: SceneReplay.disconnect,
}


def replay_problem(scene: SceneContext, changes: list[SceneChange], code: str) -> str | None:
    """The first change that does not fit the scene as it is by then, else None."""
    replay = SceneReplay.start(scene, code)
    for change in changes:
        if problem := _STEPS[type(change)](replay, change):
            return problem
    return None
