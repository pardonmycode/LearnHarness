"""Who is calling the API: the active API client behind a bearer token."""

from __future__ import annotations

from django.http import HttpRequest
from django.utils import timezone

from .models import ApiClient, hash_token


def authenticate(request: HttpRequest) -> ApiClient | None:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    client = ApiClient.objects.filter(token_hash=hash_token(token.strip()), active=True).first()
    if client is not None:
        ApiClient.objects.filter(pk=client.pk).update(last_used_at=timezone.now())
    return client
