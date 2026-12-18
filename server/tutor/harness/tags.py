"""Wraps text from the child or the project in a tag the AI treats as content."""

from __future__ import annotations

import re


def tag(name: str, text: str) -> str:
    # No closing tag inside the child's text may end the block early, however it is spelled
    # (</Projekt>, </ projekt >, ...).
    closing = re.compile(rf"<\s*/\s*{re.escape(name)}", re.IGNORECASE)
    return f"<{name}>\n{closing.sub(f'</ {name}', text)}\n</{name}>"
