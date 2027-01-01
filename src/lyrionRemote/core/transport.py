from __future__ import annotations

from typing import Any, Protocol


class LyrionTransport(Protocol):
    async def connect(self) -> None: ...

    async def close(self) -> None: ...

    async def query(
        self, player_id: str | None, *command: str
    ) -> dict[str, Any]: ...

    async def command(self, player_id: str | None, *command: str) -> None: ...
