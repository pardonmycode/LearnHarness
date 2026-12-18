"""What every engine service needs for one request: the session, the AI settings, the model."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from ..models import AiSettings, TutorSession
from ..providers import Provider


@dataclass
class TutorContext:
    session: TutorSession
    settings: AiSettings
    provider_factory: Callable[[], Provider]
    _provider: Provider | None = field(default=None, repr=False)

    @property
    def provider(self) -> Provider:
        """Created on first use, so requests that need no AI never build a client."""
        if self._provider is None:
            self._provider = self.provider_factory()
        return self._provider
