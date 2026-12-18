"""Questions of the offline helper about a child's project, from data/plan_questions.json."""

from __future__ import annotations

from .data_files import load

PLAN_QUESTIONS: tuple[str, ...] = tuple(load("plan_questions.json"))
