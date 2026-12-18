"""Server addresses: normal form, and comparison for the device token."""

from __future__ import annotations

from PyQt6.QtCore import QUrl
from PyQt6.QtNetwork import QNetworkRequest


def normalize_server_url(text: str) -> str:
    url = text.strip().rstrip("/")
    if url and "://" not in url:
        url = f"http://{url}"
    return url


def same_server(first: str, second: str) -> bool:
    """True when both addresses point to the same scheme, host and port."""
    a, b = QUrl(first.strip()), QUrl(second.strip())
    return (
        bool(a.host())
        and a.scheme() == b.scheme()
        and a.host().casefold() == b.host().casefold()
        and a.port(-1) == b.port(-1)
    )


def authorize(request: QNetworkRequest, token: str) -> QNetworkRequest:
    """Adds the device token. Redirects are followed only to the same scheme, host and port,
    so the token never travels to another server."""
    if token:
        request.setRawHeader(b"Authorization", f"Bearer {token}".encode())
    request.setAttribute(
        QNetworkRequest.Attribute.RedirectPolicyAttribute,
        QNetworkRequest.RedirectPolicy.SameOriginRedirectPolicy,
    )
    return request
