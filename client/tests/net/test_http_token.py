"""The device token only goes to the learning server when it is the administration itself."""

from __future__ import annotations

from http_stub import JsonHandler, serve
from PyQt6.QtNetwork import QNetworkRequest
from pytestqt.qtbot import QtBot

from learnharness_client.net.admin_client import AdminClient
from learnharness_client.net.http_tutor_client import HttpTutorClient, same_server


def test_same_server() -> None:
    assert same_server("http://schule:8000", "http://SCHULE:8000/")
    assert not same_server("http://schule:8000", "http://schule:8001")
    assert not same_server("http://schule:8000", "https://schule:8000")
    assert not same_server("http://lernserver:8000", "http://verwaltung:8000")
    assert not same_server("http://schule:8000", "")


def test_token_header_only_when_given(qtbot: QtBot) -> None:
    with_token = HttpTutorClient("http://schule:8000", token=" geheim ")
    request = with_token._authorize(QNetworkRequest())
    assert bytes(request.rawHeader(b"Authorization")) == b"Bearer geheim"
    without = HttpTutorClient("http://schule:8000")
    assert not without._authorize(QNetworkRequest()).hasRawHeader(b"Authorization")


def test_a_redirect_to_another_server_does_not_get_the_token(qtbot: QtBot) -> None:
    seen: list[str | None] = []

    class Elsewhere(JsonHandler):
        def do_GET(self) -> None:  # noqa: N802 - http.server API
            seen.append(self.headers.get("Authorization"))
            self.reply(200, {"type": "child_profile_list", "profiles": []})

    with serve(Elsewhere) as other:

        class Redirecting(JsonHandler):
            def do_GET(self) -> None:  # noqa: N802 - http.server API
                self.send_response(302)
                self.send_header("Location", f"{other}{self.path}")
                self.send_header("Content-Length", "0")
                self.end_headers()

        with serve(Redirecting) as url:
            client = AdminClient(url, "geheim")
            reply = client._send("GET", "/children/", None)
            qtbot.waitUntil(reply.isFinished, timeout=5000)
    assert seen == []  # not followed at all, so the token stays with the configured server
