"""Claude through the Claude Code CLI (``claude -p``), with the login of the computer's user.

No API key: the CLI uses the Claude account it is logged in with (``claude auth login``), for
example a Pro or Max subscription. Each request starts one short ``claude -p`` process without
tools, settings, MCP servers or a saved session, so it only answers with text.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
from collections.abc import Iterator
from typing import Any

from ..models import AiSettings
from .base import Message, Provider, ProviderError, Usage

CLI_ENV = "CLAUDE_CLI_PATH"  # optional: full path to the claude program
TIMEOUT_SECONDS = 180
STATUS_TIMEOUT_SECONDS = 20
STDERR_TAIL = 500
LOGIN_HINT = "Melde die Claude-CLI auf dem Server an: claude auth login"


def cli_path() -> str | None:
    configured = os.environ.get(CLI_ENV, "").strip()
    if configured:
        return configured if os.path.isfile(configured) else None
    return shutil.which("claude")


def flatten(messages: list[Message]) -> str:
    """The CLI takes one prompt: earlier turns become a transcript before the last message."""
    if len(messages) == 1:
        return messages[0]["content"]
    *history, last = messages
    turns = "\n".join(f"<{m['role']}>\n{m['content']}\n</{m['role']}>" for m in history)
    return (
        "Bisheriger Verlauf (user = Kind, assistant = du):\n"
        f"{turns}\n\n"
        "Antworte jetzt auf die letzte Nachricht:\n"
        f"<{last['role']}>\n{last['content']}\n</{last['role']}>"
    )


class ClaudeCliProvider(Provider):
    def __init__(self, model: str, max_tokens: int, effort: str, path: str | None = None) -> None:
        super().__init__(AiSettings.Provider.CLAUDE_CLI, model, max_tokens)
        self.effort = effort
        self.path = path or cli_path()

    # -- process -------------------------------------------------------------------------

    def _command(self, system: str, output_format: str) -> list[str]:
        if not self.path:
            raise ProviderError(
                "Das Programm „claude“ wurde nicht gefunden. Installiere die Claude-CLI oder "
                f"trage den Pfad als {CLI_ENV} in server/.env ein."
            )
        command = [
            self.path,
            "--print",
            "--output-format",
            output_format,
            "--model",
            self.model,
            "--system-prompt",
            system,
            "--tools",
            "",
            "--setting-sources",
            "",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--no-session-persistence",
        ]
        if output_format == "stream-json":
            command += ["--verbose", "--include-partial-messages"]
        if self.effort:
            command += ["--effort", self.effort]
        return command

    def _environment(self) -> dict[str, str]:
        env = dict(os.environ)
        # With a key in the environment the CLI would bill the API instead of the login.
        env.pop("ANTHROPIC_API_KEY", None)
        env.pop("ANTHROPIC_AUTH_TOKEN", None)
        env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(self.max_tokens)
        return env

    def _start(self, command: list[str]) -> subprocess.Popen[str]:
        try:
            return subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                env=self._environment(),
                cwd=tempfile.gettempdir(),  # no project folder, no CLAUDE.md of the server
            )
        except OSError as exc:
            raise ProviderError(f"Die Claude-CLI startet nicht: {exc}") from exc

    def _finish(self, result: dict[str, Any] | None, process: subprocess.Popen[str]) -> None:
        stderr = (process.stderr.read() if process.stderr else "")[-STDERR_TAIL:].strip()
        if result is None:
            raise ProviderError(f"Die Claude-CLI hat nicht geantwortet. {stderr}".strip())
        usage = result.get("usage") or {}
        self.usage = Usage(
            (usage.get("input_tokens") or 0)
            + (usage.get("cache_creation_input_tokens") or 0)
            + (usage.get("cache_read_input_tokens") or 0)
            or None,
            usage.get("output_tokens"),
        )
        if result.get("is_error"):
            raise ProviderError(describe_error(str(result.get("result") or stderr)))
        if result.get("stop_reason") == "refusal":
            raise ProviderError("Claude hat die Anfrage abgelehnt (refusal)")
        if result.get("stop_reason") == "max_tokens":
            raise ProviderError("Antwort abgeschnitten (Höchstlänge erreicht)")

    def _run(
        self, system: str, messages: list[Message], output_format: str, extra: list[str]
    ) -> tuple[subprocess.Popen[str], threading.Timer]:
        process = self._start(self._command(system, output_format) + extra)
        timer = threading.Timer(TIMEOUT_SECONDS, process.kill)
        timer.start()
        try:
            assert process.stdin is not None
            process.stdin.write(flatten(messages))
            process.stdin.close()
            return process, timer
        except OSError as exc:
            timer.cancel()
            process.kill()
            raise ProviderError(f"Die Claude-CLI nimmt keine Eingabe an: {exc}") from exc

    # -- Provider ------------------------------------------------------------------------

    def stream(self, system: str, messages: list[Message]) -> Iterator[str]:
        process, timer = self._run(system, messages, "stream-json", [])
        result: dict[str, Any] | None = None
        try:
            assert process.stdout is not None
            for line in process.stdout:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if event.get("type") == "result":
                    result = event
                    continue
                if event.get("type") != "stream_event":
                    continue
                inner = event.get("event") or {}
                delta = inner.get("delta") or {}
                if inner.get("type") == "content_block_delta" and delta.get("type") == "text_delta":
                    yield delta.get("text", "")
            process.wait()
        finally:
            timer.cancel()
            if process.poll() is None:  # the caller stopped reading
                process.kill()
                process.wait()
        self._finish(result, process)

    def complete_json(self, system: str, messages: list[Message], schema: dict[str, Any]) -> str:
        process, timer = self._run(system, messages, "json", ["--json-schema", json.dumps(schema)])
        try:
            assert process.stdout is not None
            output = process.stdout.read()
            process.wait()
        finally:
            timer.cancel()
        try:
            result = json.loads(output) if output.strip() else None
        except ValueError:
            result = None
        self._finish(result if isinstance(result, dict) else None, process)
        assert result is not None
        structured = result.get("structured_output")
        if structured is not None:
            return json.dumps(structured, ensure_ascii=False)
        text = str(result.get("result") or "")
        if not text:
            raise ProviderError("Leere Antwort")
        return text

    def _status(self) -> dict[str, Any] | None:
        if not self.path:
            return None
        try:
            done = subprocess.run(
                [self.path, "auth", "status"],
                capture_output=True,
                text=True,
                timeout=STATUS_TIMEOUT_SECONDS,
                env=self._environment(),
                cwd=tempfile.gettempdir(),
            )
            data = json.loads(done.stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def ping(self) -> bool:
        """Logged in? Asks the CLI only, without a request to the model."""
        status = self._status()
        return bool(status and status.get("loggedIn"))

    def diagnose(self) -> str | None:
        """For the connection test: login first, then one tiny real request."""
        if not self.path:
            return (
                "Das Programm „claude“ wurde nicht gefunden. Installiere die Claude-CLI oder "
                f"trage den Pfad als {CLI_ENV} in server/.env ein."
            )
        status = self._status()
        if status is None:
            return "Die Claude-CLI antwortet nicht auf „claude auth status“."
        if not status.get("loggedIn"):
            return f"Die Claude-CLI ist nicht angemeldet. {LOGIN_HINT}"
        try:
            self.complete_json(
                "Antworte knapp.",
                [{"role": "user", "content": "Antworte mit ok = true."}],
                {
                    "type": "object",
                    "properties": {"ok": {"type": "boolean"}},
                    "required": ["ok"],
                },
            )
        except ProviderError as exc:
            return str(exc)
        return None


def describe_error(text: str) -> str:
    folded = text.casefold()
    if "selected model" in folded or ("model" in folded and "not exist" in folded):
        return "Dieses Modell kennt die Claude-CLI nicht oder dein Konto darf es nicht nutzen."
    if "log in" in folded or "login" in folded or "not logged" in folded or "/login" in folded:
        return f"Die Claude-CLI ist nicht angemeldet. {LOGIN_HINT}"
    if "limit" in folded:
        return "Das Nutzungslimit des Claude-Kontos ist gerade erreicht."
    return f"Claude-CLI meldet: {text[:STDERR_TAIL]}"
