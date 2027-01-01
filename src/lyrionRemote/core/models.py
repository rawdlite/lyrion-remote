from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PlayerInfo:
    player_id: str
    name: str
    model: str | None = None
    model_type: str | None = None
    firmware: str | None = None
    ip: str | None = None
    connected: bool = False


@dataclass(frozen=True, slots=True)
class Track:
    title: str | None = None
    artist: str | None = None
    album: str | None = None
    url: str | None = None
    duration: int | None = None
    artwork_url: str | None = None


@dataclass(frozen=True, slots=True)
class PlayerSnapshot:
    player: PlayerInfo
    power: bool | None = None
    mode: str | None = None
    volume: int | None = None
    muted: bool = False
    track: Track | None = None
    position: int | None = None
    duration: int | None = None
    playlist_tracks: int | None = None
    shuffle: str | None = None
    repeat: str | None = None
    sync_group: tuple[str, ...] = ()
