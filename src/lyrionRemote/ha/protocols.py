from __future__ import annotations

from collections.abc import Callable
from typing import Protocol


class MqttClient(Protocol):
    on_connect: Callable[[], None] | None
    on_message: Callable[[str, str], None] | None

    def connect(self) -> None: ...

    def disconnect(self) -> None: ...

    def publish(
        self, topic: str, payload: str, retain: bool = False
    ) -> None: ...

    def subscribe(self, topic: str) -> None: ...
