"""Reads the demo content of the fake server from the JSON files in data/."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from learnharness_protocol.exercises import Exercise
from pydantic import TypeAdapter

DATA = Path(__file__).with_name("data")
_EXERCISE: TypeAdapter[Exercise] = TypeAdapter(Exercise)


def load(name: str) -> Any:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def exercise(data: dict[str, Any], **fields: Any) -> Exercise:
    """A protocol exercise from the data file; id and skill usually come from where it is used."""
    return _EXERCISE.validate_python({**data, **fields})
