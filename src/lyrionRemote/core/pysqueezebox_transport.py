from __future__ import annotations

from typing import Any

import aiohttp
from pysqueezebox import Server

from lyrionRemote.core.errors import LyrionCommandError, LyrionConnectionError


class PysqueezeboxTransport:
    def __init__(
        self,
        host: str,
        port: int = 9000,
        username: str | None = None,
        password: str | None = None,
        https: bool = False,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.https = https
        self._session = session
        self._owns_session = session is None
        self._server: Server | None = None

    async def connect(self) -> None:
        if self._server is not None:
            return
        if self._session is None:
            self._session = aiohttp.ClientSession()
        self._server = Server(
            session=self._session,
            host=self.host,
            port=self.port,
            username=self.username,
            password=self.password,
            https=self.https,
        )

    async def close(self) -> None:
        self._server = None
        if self._owns_session and self._session is not None:
            await self._session.close()
            self._session = None

    def _require_server(self) -> Server:
        if self._server is None:
            raise LyrionConnectionError("Lyrion transport is not connected")
        return self._server

    async def query(
        self, player_id: str | None, *command: str
    ) -> dict[str, Any]:
        result = await self._require_server().async_query(
            *command, player=player_id or ""
        )
        if result is None:
            raise LyrionConnectionError(
                f"LMS query failed: {' '.join(command)}"
            )
        return dict(result)

    async def command(self, player_id: str | None, *command: str) -> None:
        success = await self._require_server().async_command(
            *command, player=player_id or ""
        )
        if not success:
            raise LyrionCommandError(
                f"LMS command failed: {' '.join(command)}", command
            )
