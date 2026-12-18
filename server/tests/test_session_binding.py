"""A session belongs to the PC that opened it, and a server error reaches the child as a
message instead of a dropped connection."""

from __future__ import annotations

import json
from typing import Any

import pytest
from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.test import Client
from learnharness_protocol import StudentMessage
from tutor_helpers import auth_headers

from children.models import ApiClient
from tutor import engine
from tutor.models import TutorSession

pytestmark = pytest.mark.django_db


def _stream(session: TutorSession, token: str) -> WebsocketCommunicator:
    from learnharness_server.asgi import application

    return WebsocketCommunicator(
        application,
        f"/api/v1/sessions/{session.id}/stream",
        headers=[(b"authorization", f"Bearer {token}".encode())],
    )


def test_another_pc_cannot_use_the_session(client: Client, session: TutorSession) -> None:
    other = ApiClient.issue("PC 2")[1]
    response = client.post(
        f"/api/v1/sessions/{session.id}/hints",
        {"task_id": "godot-start"},
        content_type="application/json",
        **auth_headers(other),
    )
    assert response.status_code == 404
    progress = client.get(f"/api/v1/progress?session_id={session.id}", **auth_headers(other))
    assert progress.json()["skills"] == []

    async def connect() -> bool:
        connected, _ = await _stream(session, other).connect()
        return connected

    assert async_to_sync(connect)() is False


@pytest.mark.django_db(transaction=True)
def test_an_unexpected_error_is_a_message_for_the_child(
    token: str, session: TutorSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(self: engine.Tutor, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError("bug in a harness rule")

    monkeypatch.setattr(engine.Tutor, "handle", broken)

    async def talk() -> dict[str, Any]:
        communicator = _stream(session, token)
        connected, _ = await communicator.connect()
        assert connected
        message = StudentMessage(session_id=session.id, project_id="spiel", message="Hi")
        await communicator.send_to(text_data=message.model_dump_json())
        answer = json.loads(await communicator.receive_from(timeout=5))
        await communicator.disconnect()
        return answer

    answer = async_to_sync(talk)()
    assert answer["type"] == "error" and answer["code"] == "server_error"
