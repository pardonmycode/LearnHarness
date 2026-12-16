"""Claude through the Claude Code CLI, with a fake ``claude`` program instead of the real one."""

from __future__ import annotations

import json
import stat
import sys
from pathlib import Path

import pytest

from tutor import providers
from tutor.models import AiSettings
from tutor.providers.claude_cli_provider import ClaudeCliProvider, flatten

pytestmark = pytest.mark.django_db

FAKE_CLI = """#!{python}
import json, os, sys
args = sys.argv[1:]
with open({record!r}, "w", encoding="utf-8") as f:
    json.dump({{"args": args, "stdin": "" if args[:2] == ["auth", "status"] else sys.stdin.read(),
               "api_key": os.environ.get("ANTHROPIC_API_KEY"),
               "max_tokens": os.environ.get("CLAUDE_CODE_MAX_OUTPUT_TOKENS")}}, f)
mode = {mode!r}
if args[:2] == ["auth", "status"]:
    print(json.dumps({{"loggedIn": mode != "logged_out"}}))
    sys.exit(0)
usage = {{"input_tokens": 3, "cache_read_input_tokens": 7, "output_tokens": 5}}
if mode == "error":
    print(json.dumps({{"type": "result", "is_error": True, "usage": usage,
                      "result": "There's an issue with the selected model (x)."}}))
    sys.exit(1)
if "stream-json" in args:
    for piece in ["Hal", "lo!"]:
        delta = {{"type": "text_delta", "text": piece}}
        event = {{"type": "content_block_delta", "index": 0, "delta": delta}}
        print(json.dumps({{"type": "stream_event", "event": event}}))
    print(json.dumps({{"type": "result", "is_error": False, "stop_reason": "end_turn",
                      "usage": usage, "result": "Hallo!"}}))
else:
    print(json.dumps({{"type": "result", "is_error": False, "stop_reason": "end_turn",
                      "usage": usage, "result": "{{}}", "structured_output": {{"ok": True}}}}))
"""


def fake_cli(tmp_path: Path, mode: str = "ok") -> tuple[Path, Path]:
    record = tmp_path / "record.json"
    script = tmp_path / "claude"
    script.write_text(
        FAKE_CLI.format(python=sys.executable, record=str(record), mode=mode), encoding="utf-8"
    )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script, record


@pytest.mark.skipif(sys.platform == "win32", reason="the fake CLI is a shebang script")
def test_stream_and_json_through_the_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script, record = fake_cli(tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-must-not-reach-the-cli")
    provider = ClaudeCliProvider("claude-opus-5-5", 900, "low", str(script))

    assert "".join(provider.stream("Sei nett.", [{"role": "user", "content": "Hi"}])) == "Hallo!"
    seen = json.loads(record.read_text(encoding="utf-8"))
    assert seen["stdin"] == "Hi"
    assert seen["api_key"] is None and seen["max_tokens"] == "900"
    args = seen["args"]
    assert args[args.index("--system-prompt") + 1] == "Sei nett."
    assert args[args.index("--tools") + 1] == ""
    assert args[args.index("--effort") + 1] == "low"
    assert provider.usage.input_tokens == 10 and provider.usage.output_tokens == 5

    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}}
    text = provider.complete_json("s", [{"role": "user", "content": "x"}], schema)
    assert json.loads(text) == {"ok": True}
    args = json.loads(record.read_text(encoding="utf-8"))["args"]
    assert json.loads(args[args.index("--json-schema") + 1]) == schema
    assert provider.ping() and provider.diagnose() is None


@pytest.mark.skipif(sys.platform == "win32", reason="the fake CLI is a shebang script")
def test_cli_errors_in_plain_words(tmp_path: Path) -> None:
    script, _ = fake_cli(tmp_path, mode="error")
    provider = ClaudeCliProvider("x", 100, "", str(script))
    with pytest.raises(providers.ProviderError, match="Modell"):
        list(provider.stream("s", [{"role": "user", "content": "x"}]))

    logged_out, _ = fake_cli(tmp_path, mode="logged_out")
    provider = ClaudeCliProvider("x", 100, "", str(logged_out))
    assert not provider.ping()
    assert "claude auth login" in (provider.diagnose() or "")


def test_missing_cli_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_CLI_PATH", "/gibt/es/nicht/claude")
    settings = AiSettings.load()
    settings.provider = AiSettings.Provider.CLAUDE_CLI
    provider = providers.get_provider(settings)
    assert isinstance(provider, ClaudeCliProvider) and provider.model == "claude-opus-5-5"
    assert not provider.ping()
    assert "nicht gefunden" in (providers.connection_problem(settings) or "")


def test_history_becomes_one_prompt() -> None:
    text = flatten(
        [
            {"role": "user", "content": "Frage 1"},
            {"role": "assistant", "content": "Antwort 1"},
            {"role": "user", "content": "Frage 2"},
        ]
    )
    assert text.index("Antwort 1") < text.index("Frage 2")
    assert text.endswith("<user>\nFrage 2\n</user>")
