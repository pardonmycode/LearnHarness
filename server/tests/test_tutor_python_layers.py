"""Python games stay in modules: logic without drawing, new code in the right file."""

from __future__ import annotations

from typing import Any

import pytest
from learnharness_protocol import ErrorMessage, LearningResponse, StudentMessage
from tutor_helpers import ScriptedProvider

from tutor import engine, harness
from tutor.harness.checks import HarnessRejected
from tutor.models import AiSettings, TutorSession

FILES = ["main.py", "game/app.py", "game/logic/world.py"]


def _plan(**overrides: Any) -> dict[str, Any]:
    data = {
        "title": "Münzen sammeln",
        "goal": "Die Figur sammelt Münzen.",
        "message": "Los geht's!",
        "skill": "variables",
        "steps": [
            {"title": "Was ist ein Zähler?", "kind": "understand"},
            {"title": "Zähler einbauen", "kind": "exercise"},
        ],
        "open_file": "",
    }
    data.update(overrides)
    return data


def _ask(session: TutorSession, **extra: Any) -> ErrorMessage | LearningResponse:
    message = StudentMessage(
        intent="mission",
        session_id=session.id,
        project_id="spiel",
        language="python",
        file="main.py",
        message="Münzen sollen Punkte geben",
        **{"project_files": FILES, **extra},
    )
    response = engine.Tutor(session).handle(message)
    assert isinstance(response, ErrorMessage | LearningResponse)
    return response


def test_logic_files_are_found_by_their_folder() -> None:
    assert harness.python_layers.is_logic_file("game/logic/player.py")
    assert harness.python_layers.is_logic_file("Game\\Logic\\world.py")
    assert not harness.python_layers.is_logic_file("logic.py")
    assert not harness.python_layers.is_logic_file("game/view/renderer.py")


def test_new_frontend_import_in_logic_is_rejected() -> None:
    before = "class World:\n    pass\n"
    after = "import pygame\n" + before
    reason = harness.check_logic_code("game/logic/world.py", before, after)
    assert reason and "pygame" in reason and "view/" in reason
    assert harness.check_logic_code("game/view/renderer.py", before, after) is None
    # A file that already imported it is not blocked by the next small step.
    assert harness.check_logic_code("game/logic/world.py", after, after + "x = 1\n") is None


def test_pymunk_is_fine_in_logic() -> None:
    assert harness.check_logic_code("game/logic/world.py", "", "import pymunk\n") is None


def test_review_finds_drawing_in_logic_even_in_broken_code() -> None:
    code = "from ursina import Entity\nimport math\ndef f(:\n"
    found = harness.logic_findings("game/logic/player.py", code, first_line=10)
    assert [line for _, line in found] == [10]
    assert "ursina" in found[0][0]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("", None),
        ("game/logic/world.py", ("game/logic/world.py", True)),
        ("./Game/Logic/World.py", ("game/logic/world.py", True)),
        ("game/logic/coin.py", ("game/logic/coin.py", False)),
    ],
)
def test_python_open_file(value: str, expected: tuple[str, bool] | None) -> None:
    assert harness.check_python_open_file(value, FILES, "main.py") == expected


@pytest.mark.parametrize(
    "wrong", ["main.py", "game/logic/random.py", "pygame.py", "Mein Spiel.py", "notes.txt"]
)
def test_python_open_file_rejects(wrong: str) -> None:
    with pytest.raises(HarnessRejected):
        harness.check_python_open_file(wrong, FILES, "main.py")


@pytest.mark.django_db
def test_prompts_carry_files_and_architecture_notes() -> None:
    settings = AiSettings.load()
    assert harness.MISSION_PYTHON_FILES_NOTE in harness.system_prompt(
        "mission", settings, language="python"
    )
    assert harness.REVIEW_PYTHON_NOTE in harness.system_prompt(
        "review", settings, language="python"
    )
    assert "Grundgerüst" in harness.system_prompt("review", settings, language="python", game=True)


@pytest.mark.django_db
def test_mission_for_another_module_names_it(
    session: TutorSession, scripted: dict[str, ScriptedProvider]
) -> None:
    scripted["provider"] = ScriptedProvider(
        json_answers=[_plan(open_file="game/logic/world.py", steps=[])]
    )
    response = _ask(session)
    assert isinstance(response, ErrorMessage) and response.code == "open_other_file"
    assert "game/logic/world.py" in response.message_for_child
    assert response.file == "game/logic/world.py"
    assert "<dateien>\nmain.py\ngame/app.py" in scripted["provider"].calls[0][1][0]["content"]


@pytest.mark.django_db
def test_mission_for_a_new_module_lets_the_app_create_it(
    session: TutorSession, scripted: dict[str, ScriptedProvider]
) -> None:
    scripted["provider"] = ScriptedProvider(json_answers=[_plan(open_file="game/logic/coin.py")])
    response = _ask(session)
    assert isinstance(response, ErrorMessage) and response.code == "create_file"
    assert response.file == "game/logic/coin.py"
    assert "neue Datei game/logic/coin.py" in response.message_for_child


@pytest.mark.django_db
def test_mission_in_the_open_file_plans_normally(
    session: TutorSession, scripted: dict[str, ScriptedProvider]
) -> None:
    scripted["provider"] = ScriptedProvider(json_answers=[_plan()])
    response = _ask(session)
    assert isinstance(response, LearningResponse) and response.mission is not None


def test_error_without_file_leaves_the_field_out_for_older_apps() -> None:
    assert "file" not in ErrorMessage(code="x", message_for_child="y").model_dump_json()
    with_file = ErrorMessage(code="x", message_for_child="y", file="a.py")
    assert '"file":"a.py"' in with_file.model_dump_json()


@pytest.mark.django_db
def test_older_apps_get_only_the_text(
    session: TutorSession, scripted: dict[str, ScriptedProvider]
) -> None:
    scripted["provider"] = ScriptedProvider(json_answers=[_plan(open_file="game/logic/coin.py")])
    response = _ask(session, protocol_version="1.13")
    assert isinstance(response, ErrorMessage) and response.code == "open_other_file"
    assert response.file is None and "Neues Skript" in response.message_for_child
