"""HTTP part of the learning-server protocol (``/api/v1``); the tutor stream is in consumers.py.

The app sends its device token (the same as for the administration). Without
``TUTOR_REQUIRE_TOKEN=0`` requests without a valid token are rejected, so nobody else on the
network can use the (possibly paid) AI.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from django.conf import settings
from django.http import HttpRequest, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from learnharness_protocol import (
    GODOT_TASK_ID,
    TASKS,
    CodeSubmission,
    ErrorMessage,
    HealthStatus,
    HintRequest,
    ProgressUpdate,
    SessionCreate,
    SessionInfo,
    Submission,
)
from pydantic import ValidationError

from children.auth import authenticate
from children.models import ApiClient, Child
from learnharness_server.api_common import error_response, json_response

from .engine import TOO_FAST, Tutor
from .models import TutorSession
from .providers import model_available
from .rate_limits import sessions_too_fast

View = Callable[..., JsonResponse]


def _status(error: ErrorMessage) -> int:
    return {"rate_limited": 429, "model_unavailable": 503}.get(error.code, 400)


def tutor_client(request: HttpRequest) -> tuple[bool, ApiClient | None]:
    client = authenticate(request)
    return (client is not None or not settings.TUTOR_REQUIRE_TOKEN), client


def tutor_view(methods: set[str]) -> Callable[[View], View]:
    def decorator(view: View) -> View:
        @csrf_exempt
        @wraps(view)
        def wrapper(request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
            if request.method not in methods:
                return error_response(405, "method_not_allowed", "Diese Aktion gibt es hier nicht.")
            allowed, client = tutor_client(request)
            if not allowed:
                return error_response(
                    401, "unauthorized", "Die App ist nicht beim Server angemeldet."
                )
            try:
                return view(request, client, *args, **kwargs)
            except ValidationError:
                return error_response(400, "invalid_request", "Die Anfrage war nicht gültig.")
            except TutorSession.DoesNotExist:
                return error_response(404, "unknown_session", "Die Lernsitzung ist abgelaufen.")

        return wrapper

    return decorator


@csrf_exempt
def health(request: HttpRequest) -> JsonResponse:
    # No token needed: the app shows the connection status before anything else.
    ok, latency = model_available()
    return json_response(HealthStatus(server_ok=True, model_ok=ok, latency_ms=latency))


@tutor_view({"POST"})
def sessions(request: HttpRequest, client: ApiClient | None) -> JsonResponse:
    if sessions_too_fast(client):
        return error_response(429, "rate_limited", TOO_FAST)
    data = SessionCreate.model_validate_json(request.body)
    child = Child.objects.filter(pk=data.student_profile_id, active=True).first()
    if child is not None:
        child.touch()
    session = TutorSession.objects.create(
        child=child,
        profile_id=data.student_profile_id,
        pseudonym=data.student_pseudonym,
        experience_level=data.experience_level,
        project_id=data.project_id[:200],
        api_client=client,
    )
    return json_response(
        SessionInfo(
            session_id=session.id,
            student_pseudonym=session.pseudonym,
            current_task_id=GODOT_TASK_ID,
        ),
        201,
    )


def _session(session_id: str, client: ApiClient | None) -> TutorSession:
    session = TutorSession.objects.select_related("child").get(pk=session_id)
    if not session.belongs_to(client):
        raise TutorSession.DoesNotExist  # the same answer as for an unknown session
    TutorSession.objects.filter(pk=session.pk).update(last_activity=timezone.now())
    return session


@tutor_view({"POST"})
def hints(request: HttpRequest, client: ApiClient | None, session_id: str) -> JsonResponse:
    request_data = HintRequest.model_validate_json(request.body)
    result = Tutor(_session(session_id, client)).hint(request_data.task_id)
    return json_response(result, _status(result) if isinstance(result, ErrorMessage) else 200)


@tutor_view({"GET"})
def task_detail(request: HttpRequest, client: ApiClient | None, task_id: str) -> JsonResponse:
    task = TASKS.get(task_id)
    if task is None:
        return error_response(404, "unknown_task", "Diese Aufgabe kenne ich nicht.")
    return json_response(task)


@tutor_view({"POST"})
def exercise_submission(
    request: HttpRequest, client: ApiClient | None, exercise_id: str
) -> JsonResponse:
    submission = Submission.model_validate_json(request.body)
    if submission.exercise_id != exercise_id or not submission.session_id:
        return error_response(400, "invalid_request", "Die Anfrage war nicht gültig.")
    result = Tutor(_session(submission.session_id, client)).review_submission(submission)
    status = 404 if isinstance(result, ErrorMessage) else 200
    return json_response(result, status)


@tutor_view({"POST"})
def code_submission(request: HttpRequest, client: ApiClient | None, task_id: str) -> JsonResponse:
    submission = CodeSubmission.model_validate_json(request.body)
    if submission.task_id != task_id:
        return error_response(400, "invalid_request", "Die Anfrage war nicht gültig.")
    result = Tutor(_session(submission.session_id, client)).review_code(submission)
    return json_response(result, _status(result) if isinstance(result, ErrorMessage) else 200)


@tutor_view({"GET"})
def progress(request: HttpRequest, client: ApiClient | None) -> JsonResponse:
    session_id = request.GET.get("session_id", "")
    session = TutorSession.objects.select_related("child").filter(pk=session_id).first()
    if session is None or session.child is None or not session.belongs_to(client):
        return json_response(ProgressUpdate())
    return json_response(session.child.progress())
