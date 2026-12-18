"""JSON responses shared by the API views of all apps."""

from __future__ import annotations

from django.http import JsonResponse
from learnharness_protocol import ErrorMessage
from pydantic import BaseModel


def json_response(model: BaseModel, status: int = 200) -> JsonResponse:
    return JsonResponse(model.model_dump(mode="json"), status=status)


def error_response(status: int, code: str, message: str) -> JsonResponse:
    return json_response(ErrorMessage(code=code, message_for_child=message), status)
