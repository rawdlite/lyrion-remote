from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from typing import Any

from lyrionRemote.core.errors import (
    AmbiguousPlayerError,
    PlayerNotFoundError,
)
from lyrionRemote.core.models import PlayerInfo, PlayerSnapshot, Track
from lyrionRemote.core.transport import LyrionTransport

_SHUFFLE_MODES = ("none", "song", "album")
_REPEAT_MODES = ("none", "song", "playlist")
_PLAY_MODES = ("play", "load", "add", "insert")


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _as_bool(value: Any) -> bool | None:
    result = _as_int(value)
    if result is None:
        return None
    return bool(result)


def _as_str(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    return None


def _parse_player(item: dict[str, Any]) -> PlayerInfo | None:
    player_id = item.get("playerid")
    name = item.get("name")
    if not isinstance(player_id, str) or not isinstance(name, str):
        return None

    model = _as_str(item.get("modelname")) or _as_str(item.get("model"))
    model_type = _as_str(item.get("model"))
    firmware = item.get("firmware")
    firmware_text = (
        str(firmware)
        if firmware not in (None, 0, "0")
        else None
    )
    connected_value = _as_bool(item.get("player_connected"))

    return PlayerInfo(
        player_id=player_id,
        name=name,
        model=model,
        model_type=model_type,
        firmware=firmware_text,
        ip=_as_str(item.get("ip")),
        connected=True if connected_value is None else connected_value,
    )


def _parse_track(result: dict[str, Any]) -> Track | None:
    track_data: dict[str, Any] | None = None
    remote_meta = result.get("remoteMeta")
    if isinstance(remote_meta, dict):
        track_data = remote_meta
    else:
        playlist = result.get("playlist_loop")
        index = _as_int(result.get("playlist_cur_index"))
        if (
            isinstance(playlist, list)
            and index is not None
            and 0 <= index < len(playlist)
            and isinstance(playlist[index], dict)
        ):
            track_data = playlist[index]

    if track_data is None:
        return None

    return Track(
        title=_as_str(track_data.get("title")),
        artist=_as_str(track_data.get("artist")),
        album=_as_str(track_data.get("album")),
        url=_as_str(track_data.get("url")),
        duration=_as_int(track_data.get("duration")),
        artwork_url=_as_str(track_data.get("artwork_url")),
    )


def _parse_sync_group(result: dict[str, Any]) -> tuple[str, ...]:
    members: list[str] = []
    master = _as_str(result.get("sync_master"))
    if master:
        members.append(master)

    slaves = result.get("sync_slaves")
    if isinstance(slaves, str):
        members.extend(part for part in slaves.split(",") if part)
    elif isinstance(slaves, list):
        members.extend(str(part) for part in slaves if part)

    return tuple(dict.fromkeys(members))


def _parse_mode(
    value: Any, modes: tuple[str, ...]
) -> str | None:
    index = _as_int(value)
    if index is None or not 0 <= index < len(modes):
        return None
    return modes[index]


def _parse_snapshot(
    player: PlayerInfo, result: dict[str, Any]
) -> PlayerSnapshot:
    connected_value = _as_bool(result.get("player_connected"))
    if connected_value is not None:
        player = replace(player, connected=connected_value)

    raw_volume = _as_int(result.get("mixer volume"))
    track = _parse_track(result)

    return PlayerSnapshot(
        player=player,
        power=_as_bool(result.get("power")),
        mode=_as_str(result.get("mode")),
        volume=abs(raw_volume) if raw_volume is not None else None,
        muted=raw_volume is not None and raw_volume < 0,
        track=track,
        position=_as_int(result.get("time")),
        duration=track.duration if track else None,
        playlist_tracks=_as_int(result.get("playlist_tracks")),
        shuffle=_parse_mode(result.get("playlist shuffle"), _SHUFFLE_MODES),
        repeat=_parse_mode(result.get("playlist repeat"), _REPEAT_MODES),
        sync_group=_parse_sync_group(result),
    )


class LyrionClient:
    def __init__(
        self,
        transport: LyrionTransport,
        default_player: str | None = None,
    ) -> None:
        self.transport = transport
        self.default_player = default_player

    async def __aenter__(self) -> LyrionClient:
        await self.connect()
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.close()

    async def connect(self) -> None:
        await self.transport.connect()

    async def close(self) -> None:
        await self.transport.close()

    async def players(self) -> list[PlayerInfo]:
        result = await self.transport.query(None, "players", "status")
        loop = result.get("players_loop")
        if not isinstance(loop, list):
            return []

        players = [
            player
            for item in loop
            if isinstance(item, dict)
            if (player := _parse_player(item)) is not None
        ]
        return players

    async def get_player(self, identifier: str | None = None) -> PlayerInfo:
        players = await self.players()
        target = identifier or self.default_player

        if target is None:
            if len(players) == 1:
                return players[0]
            if not players:
                raise PlayerNotFoundError("No players are available")
            raise AmbiguousPlayerError(
                "Multiple players are available; specify a player"
            )

        needle = target.casefold()
        matches = [
            player
            for player in players
            if needle
            in {
                player.player_id.casefold(),
                player.name.casefold(),
                (player.ip or "").casefold(),
            }
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise AmbiguousPlayerError(
                f"Multiple players match {target!r}"
            )

        partial_matches = [
            player for player in players if needle in player.name.casefold()
        ]
        if len(partial_matches) == 1:
            return partial_matches[0]
        if len(partial_matches) > 1:
            raise AmbiguousPlayerError(
                f"Multiple players match {target!r}"
            )

        raise PlayerNotFoundError(f"Player not found: {target}")

    async def _snapshot_for_player(
        self, player_info: PlayerInfo
    ) -> PlayerSnapshot:
        result = await self.transport.query(
            player_info.player_id,
            "status",
            "-",
            "1",
            "tags:acdIKlNorTuxQ",
        )
        snapshot = _parse_snapshot(player_info, result)
        if snapshot.track is not None:
            return snapshot

        playlist_tracks = _as_int(
            result.get("playlist_tracks")
        )
        if not playlist_tracks:
            return snapshot

        result = await self.transport.query(
            player_info.player_id,
            "status",
            "0",
            str(playlist_tracks),
            "tags:acdIKlNorTuxQ",
        )
        return _parse_snapshot(player_info, result)

    async def snapshot(self, player: str | None = None) -> PlayerSnapshot:
        player_info = await self.get_player(player)
        return await self._snapshot_for_player(player_info)

    async def snapshots(self) -> list[PlayerSnapshot]:
        players = await self.players()
        return [
            await self._snapshot_for_player(player)
            for player in players
        ]

    async def _send(
        self, player: str | None, *command: str
    ) -> None:
        player_info = await self.get_player(player)
        await self.transport.command(player_info.player_id, *command)

    async def play(self, player: str | None = None) -> None:
        await self._send(player, "play")

    async def pause(self, player: str | None = None) -> None:
        await self._send(player, "pause", "1")

    async def toggle_pause(self, player: str | None = None) -> None:
        await self._send(player, "pause")

    async def stop(self, player: str | None = None) -> None:
        await self._send(player, "stop")

    async def next(self, player: str | None = None) -> None:
        await self._send(player, "playlist", "index", "+1")

    async def previous(self, player: str | None = None) -> None:
        await self._send(player, "playlist", "index", "-1")

    async def power_on(self, player: str | None = None) -> None:
        await self._send(player, "power", "1")

    async def power_off(self, player: str | None = None) -> None:
        await self._send(player, "power", "0")

    async def toggle_power(self, player: str | None = None) -> None:
        current = await self.snapshot(player)
        if current.power:
            await self.power_off(player)
        else:
            await self.power_on(player)

    async def set_volume(
        self, volume: int, player: str | None = None
    ) -> None:
        if not 0 <= volume <= 100:
            raise ValueError("Volume must be between 0 and 100")
        await self._send(player, "mixer", "volume", str(volume))

    async def change_volume(
        self, delta: int, player: str | None = None
    ) -> int:
        current = await self.snapshot(player)
        target = min(100, max(0, (current.volume or 0) + delta))
        await self.set_volume(target, player)
        return target

    async def mute(
        self, muted: bool = True, player: str | None = None
    ) -> None:
        await self._send(
            player, "mixer", "muting", "1" if muted else "0"
        )

    async def unmute(self, player: str | None = None) -> None:
        await self.mute(False, player)

    async def toggle_mute(self, player: str | None = None) -> None:
        current = await self.snapshot(player)
        await self.mute(not current.muted, player)

    async def seek(
        self, position: int, player: str | None = None
    ) -> None:
        if position < 0:
            raise ValueError("Position must be zero or greater")
        await self._send(player, "time", str(position))

    async def play_url(
        self,
        url: str,
        player: str | None = None,
        mode: str = "play",
    ) -> None:
        if mode not in _PLAY_MODES:
            raise ValueError(f"Invalid play mode: {mode}")
        await self._send(player, "playlist", mode, url)

    async def play_urls(
        self,
        urls: Iterable[str],
        player: str | None = None,
        mode: str = "play",
    ) -> None:
        items = list(urls)
        if not items:
            raise ValueError("At least one URL is required")
        if mode not in _PLAY_MODES:
            raise ValueError(f"Invalid play mode: {mode}")

        player_info = await self.get_player(player)
        if mode == "play":
            await self.transport.command(
                player_info.player_id, "playlist", "play", items[0]
            )
            for url in items[1:]:
                await self.transport.command(
                    player_info.player_id, "playlist", "add", url
                )
            return

        for url in items:
            await self.transport.command(
                player_info.player_id, "playlist", mode, url
            )

    async def clear_playlist(
        self, player: str | None = None
    ) -> None:
        await self._send(player, "playlist", "clear")

    async def set_shuffle(
        self, shuffle: str, player: str | None = None
    ) -> None:
        if shuffle not in _SHUFFLE_MODES:
            raise ValueError(f"Invalid shuffle mode: {shuffle}")
        index = _SHUFFLE_MODES.index(shuffle)
        await self._send(
            player, "playlist", "shuffle", str(index)
        )

    async def set_repeat(
        self, repeat: str, player: str | None = None
    ) -> None:
        if repeat not in _REPEAT_MODES:
            raise ValueError(f"Invalid repeat mode: {repeat}")
        index = _REPEAT_MODES.index(repeat)
        await self._send(
            player, "playlist", "repeat", str(index)
        )

    async def sync(
        self,
        other_player: str,
        player: str | None = None,
    ) -> None:
        other = await self.get_player(other_player)
        await self._send(player, "sync", other.player_id)

    async def unsync(self, player: str | None = None) -> None:
        await self._send(player, "sync", "-")

    async def show(
        self,
        line1: str,
        line2: str = "",
        duration: int = 4,
        player: str | None = None,
    ) -> None:
        if duration < 0:
            raise ValueError("Duration must be zero or greater")
        await self._send(
            player, "display", line1, line2, str(duration)
        )

    async def sleep(
        self, seconds: int, player: str | None = None
    ) -> None:
        if seconds < 0:
            raise ValueError("Sleep time must be zero or greater")
        await self._send(player, "sleep", str(seconds))

    async def unsleep(self, player: str | None = None) -> None:
        await self._send(player, "sleep", "0")

    async def random_album(
        self, player: str | None = None
    ) -> None:
        await self._send(player, "randomplay", "albums")

    async def raw_command(
        self,
        command: Iterable[str],
        player: str | None = None,
    ) -> None:
        await self._send(player, *command)
