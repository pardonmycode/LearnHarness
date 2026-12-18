"""Claude through the Claude Code CLI (``claude -p``), with the login of the computer's user.

No API key: the CLI uses the Claude account it is logged in with (``claude auth login``), for
example a Pro or Max subscription. Each request starts one short ``claude -p`` process without
tools, settings, MCP servers or a saved session, so it only answers with text.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import IO, Any

from ..models import AiSettings
from .base import Message, Provider, ProviderError, Usage
from .claude_cli_support import (
    CLI_ENV,
    LOGIN_HINT,
    NOT_FOUND,
    STDERR_TAIL,
    cli_environment,
    cli_path,
    describe_error,
    flatten,
)

__all__ = ["CLI_ENV", "ClaudeCliProvider", "cli_path", "describe_error", "flatten"]

TIMEOUT_SECONDS = 180
STATUS_TIMEOUT_SECONDS = 20


class _Run:
    """One CLI process in its own empty folder (0700): no CLAUDE.md or settings from a shared
    directory reach it. stderr goes to a file, so a chatty CLI can never block on a full pipe."""

    def __init__(self, command: list[str], system: str, env: dict[str, str]) -> None:
        self._folder = tempfile.TemporaryDirectory(prefix="learnharness-claude-")
        folder = Path(self._folder.name)
        folder.chmod(0o700)
        # In a file instead of an argument: Windows limits the whole command line to 32k.
        prompt_file = folder / "system.txt"
        prompt_file.write_text(system, encoding="utf-8")
        # Closed in close(), which every caller reaches through try/finally.
        self.stderr: IO[str] = tempfile.TemporaryFile("w+", encoding="utf-8")  # noqa: SIM115
        try:
            self.process = subprocess.Popen(
                [*command, "--system-prompt-file", str(prompt_file)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=self.stderr,
                text=True,
                encoding="utf-8",
                env=env,
                cwd=folder,
            )
        except OSError as exc:
            self.close()
            raise ProviderError(f"Die Claude-CLI startet nicht: {exc}") from exc

    def stderr_tail(self) -> str:
        self.stderr.seek(0)
        return self.stderr.read()[-STDERR_TAIL:].strip()

    def close(self) -> None:
        if hasattr(self, "process") and self.process.poll() is None:
            self.process.kill()
            self.process.wait()
        self.stderr.close()
        self._folder.cleanup()


class ClaudeCliProvider(Provider):
    def __init__(self, model: str, max_tokens: int, effort: str, path: str | None = None) -> None:
        super().__init__(AiSettings.Provider.CLAUDE_CLI, model, max_tokens)
        self.effort = effort
        self.path = path or cli_path()

    # -- process -------------------------------------------------------------------------

    def _command(self, output_format: str) -> list[str]:
        if not self.path:
            raise ProviderError(NOT_FOUND)
        command = [
            self.path,
            "--print",
            "--output-format",
            output_format,
            "--model",
            self.model,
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

    def _finish(self, result: dict[str, Any] | None, stderr: str) -> dict[str, Any]:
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
        return result

    # -- Provider ------------------------------------------------------------------------

    def stream(self, system: str, messages: list[Message]) -> Iterator[str]:
        run = _Run(self._command("stream-json"), system, cli_environment(self.max_tokens))
        process = run.process
        timer = threading.Timer(TIMEOUT_SECONDS, process.kill)
        timer.start()
        result: dict[str, Any] | None = None
        try:
            if process.stdin is None or process.stdout is None:
                raise ProviderError("Die Claude-CLI hat keine Ein- oder Ausgabe.")
            try:
                process.stdin.write(flatten(messages))
                process.stdin.close()
            except OSError as exc:
                raise ProviderError(f"Die Claude-CLI nimmt keine Eingabe an: {exc}") from exc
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
            stderr = run.stderr_tail()
        finally:
            timer.cancel()
            run.close()  # also when the caller stopped reading
        self._finish(result, stderr)

    def complete_json(self, system: str, messages: list[Message], schema: dict[str, Any]) -> str:
        command = [*self._command("json"), "--json-schema", json.dumps(schema)]
        run = _Run(command, system, cli_environment(self.max_tokens))
        try:
            output, _ = run.process.communicate(flatten(messages), timeout=TIMEOUT_SECONDS)
            stderr = run.stderr_tail()
        except subprocess.TimeoutExpired:
            output, stderr = "", "Zeitüberschreitung"
        except OSError as exc:
            raise ProviderError(f"Die Claude-CLI nimmt keine Eingabe an: {exc}") from exc
        finally:
            run.close()
        try:
            parsed = json.loads(output) if output.strip() else None
        except ValueError:
            parsed = None
        result = self._finish(parsed if isinstance(parsed, dict) else None, stderr)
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
                env=cli_environment(self.max_tokens),
                cwd=Path.home(),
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
            return NOT_FOUND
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
