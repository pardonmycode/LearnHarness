"""What the Claude CLI provider needs around the process: path, prompt, environment, errors."""

from __future__ import annotations

import os
import re
import shutil

from .base import Message

CLI_ENV = "CLAUDE_CLI_PATH"  # optional: full path to the claude program
STDERR_TAIL = 500
LOGIN_HINT = "Melde die Claude-CLI auf dem Server an: claude auth login"
NOT_FOUND = (
    "Das Programm „claude“ wurde nicht gefunden. Installiere die Claude-CLI oder "
    f"trage den Pfad als {CLI_ENV} in server/.env ein."
)

# Only what the CLI needs to run and to find its login. Secrets of the server (database
# password, Django key, API keys of other providers) stay out of its process.
_PASSED_ON = {
    "PATH",
    "HOME",
    "USER",
    "LOGNAME",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TZ",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
    "XDG_CACHE_HOME",
    "XDG_STATE_HOME",
    "XDG_RUNTIME_DIR",
    "DBUS_SESSION_BUS_ADDRESS",  # keyring logins
    "CLAUDE_CONFIG_DIR",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "no_proxy",
    "NODE_EXTRA_CA_CERTS",
    "SSL_CERT_FILE",
    # Windows
    "SYSTEMROOT",
    "COMSPEC",
    "PATHEXT",
    "APPDATA",
    "LOCALAPPDATA",
    "USERPROFILE",
    "TEMP",
    "TMP",
}


def cli_path() -> str | None:
    configured = os.environ.get(CLI_ENV, "").strip()
    if configured:
        return configured if os.path.isfile(configured) else None
    return shutil.which("claude")


def cli_environment(max_tokens: int) -> dict[str, str]:
    """No ANTHROPIC_API_KEY: with a key the CLI would bill the API instead of the login."""
    env = {name: value for name, value in os.environ.items() if name in _PASSED_ON}
    env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(max_tokens)
    return env


_ROLE_TAG = re.compile(r"<(\s*/?\s*(?:user|assistant)\b)", re.IGNORECASE)


def _escape(text: str) -> str:
    """A child's message must not open or close a turn of the transcript; code such as
    a < b stays as it is."""
    return _ROLE_TAG.sub(r"‹\1", text)


def flatten(messages: list[Message]) -> str:
    """The CLI takes one prompt: earlier turns become a transcript before the last message."""
    if len(messages) == 1:
        return messages[0]["content"]
    *history, last = messages
    turns = "\n".join(f"<{m['role']}>\n{_escape(m['content'])}\n</{m['role']}>" for m in history)
    return (
        "Bisheriger Verlauf (user = Kind, assistant = du):\n"
        f"{turns}\n\n"
        "Antworte jetzt auf die letzte Nachricht:\n"
        f"<{last['role']}>\n{_escape(last['content'])}\n</{last['role']}>"
    )


def describe_error(text: str) -> str:
    folded = text.casefold()
    if "selected model" in folded or ("model" in folded and "not exist" in folded):
        return "Dieses Modell kennt die Claude-CLI nicht oder dein Konto darf es nicht nutzen."
    if "log in" in folded or "login" in folded or "not logged" in folded or "/login" in folded:
        return f"Die Claude-CLI ist nicht angemeldet. {LOGIN_HINT}"
    if "limit" in folded:
        return "Das Nutzungslimit des Claude-Kontos ist gerade erreicht."
    return f"Claude-CLI meldet: {text[:STDERR_TAIL]}"
