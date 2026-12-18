"""Wraps text from the child or the project in a tag the AI treats as content."""

from __future__ import annotations


def tag(name: str, text: str) -> str:
    # The closing tag inside the child's text must not end the block early.
    return f"<{name}>\n{text.replace(f'</{name}>', f'</ {name}>')}\n</{name}>"
