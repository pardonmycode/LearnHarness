"""Facts the server and the client's offline mode share: skills, levels and tasks."""

from __future__ import annotations

from typing import Literal

from .messages import Task

MIN_LEVEL = 1
MAX_LEVEL = 10  # the LearnAgent levels 1 to 10


def clamp_level(level: int) -> int:
    return max(MIN_LEVEL, min(MAX_LEVEL, level))


ExerciseKind = Literal[
    "multiple_choice", "fill_blanks", "ordering", "text_blanks", "find_bug"
]

# Stable skill ids, shared with the progress in the administration.
SKILLS: dict[str, str] = {
    "variables": "Variablen",
    "conditions": "Bedingungen",
    "loops": "Schleifen",
    "functions": "Funktionen",
    "movement": "Bewegung und Koordinaten",
    "input": "Eingaben (Tastatur)",
    "signals": "Signale",
    "nodes": "Knoten und Szenen",
    "arrays": "Listen und Arrays",
    "operators": "Operatoren",
    "classes": "Klassen und Objekte",
}

# Which kind of exercise each LearnAgent level uses.
LEVEL_KINDS: dict[int, ExerciseKind] = {
    1: "multiple_choice",
    2: "multiple_choice",
    3: "fill_blanks",
    4: "fill_blanks",
    5: "ordering",
    6: "text_blanks",
    7: "text_blanks",
    8: "find_bug",
    9: "find_bug",
    10: "find_bug",
}

GODOT_TASK_ID = "move_player_right"
PYTHON_TASK_ID = "python_first_program"

# The skill id each task trains; Task.skill holds its label.
TASK_SKILLS = {GODOT_TASK_ID: "movement", PYTHON_TASK_ID: "variables"}
TASK_LANGUAGES: dict[str, Literal["gdscript", "python"]] = {
    GODOT_TASK_ID: "gdscript",
    PYTHON_TASK_ID: "python",
}

TASKS: dict[str, Task] = {
    GODOT_TASK_ID: Task(
        id=GODOT_TASK_ID,
        title="Bewege deinen Spieler nach rechts",
        skill=SKILLS[TASK_SKILLS[GODOT_TASK_ID]],
        instructions=(
            "Ändere die Position deines Spielers so, dass er sich nach rechts bewegt. "
            "Schreibe den Code selbst in player.gd."
        ),
        files=["player.gd"],
    ),
    PYTHON_TASK_ID: Task(
        id=PYTHON_TASK_ID,
        title="Schreibe dein erstes Python-Programm",
        skill=SKILLS[TASK_SKILLS[PYTHON_TASK_ID]],
        instructions=(
            "Lass dein Programm etwas auf dem Bildschirm anzeigen. "
            "Schreibe den Code selbst in main.py."
        ),
        files=["main.py"],
    ),
}
