"""Fixtures of the network tests."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from admin_sync_helpers import FakeAdmin, admin_handler
from http_stub import serve


@pytest.fixture
def admin() -> Iterator[tuple[FakeAdmin, str]]:
    state = FakeAdmin()
    with serve(admin_handler(state)) as url:
        yield state, url
