from __future__ import annotations

from typing import Any

import pytest

from lyrionRemote.core import (
    AmbiguousPlayerError,
    LyrionClient,
    PlayerInfo,
    PlayerNotFoundError,
)

PLAYER_ONE = "00:11:22:33:44:55"
PLAYER_TWO = "00:11:22:33:44:66"


class FakeTransport:
    def __init__(
        self,
        players: list[dict[str, Any]] | None = None,
        statuses: dict[str, dict[str, Any]] | None = None,
        full_statuses: (
            dict[str, dict[str, Any]] | None
        ) = None,
    ) -> None:
        self.players = players or []
        self.statuses = statuses or {}
        self.full_statuses = full_statuses or {}
        self.queries: list[tuple[str | None, tuple[str, ...]]] = []
        self.commands: list[tuple[str | None, tuple[str, ...]]] = []
        self.connected = False

    async def connect(self) -> None:
        self.connected = True

    async def close(self) -> None:
        self.connected = False

    async def query(
        self, player_id: str | None, *command: str
    ) -> dict[str, Any]:
        self.queries.append((player_id, command))
        if command == ("players", "status"):
            return {"players_loop": self.players}
        if command[:2] == ("status", "-") and player_id in self.statuses:
            return self.statuses[player_id]
        if command[:2] == ("status", "0") and player_id in self.full_statuses:
            return self.full_statuses[player_id]
        raise AssertionError(f"Unexpected query: {command}")

    async def command(
        self, player_id: str | None, *command: str
    ) -> None:
        self.commands.append((player_id, command))


def player(
    player_id: str,
    name: str,
    ip: str | None = None,
) -> dict[str, Any]:
    return {
        "playerid": player_id,
        "name": name,
        "modelname": "Squeezebox Radio",
        "model": "baby",
        "firmware": 8,
        "ip": ip,
        "player_connected": 1,
    }


def status(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "player_connected": 1,
        "power": 1,
        "mode": "play",
        "mixer volume": 35,
        "time": 12,
        "playlist_tracks": 1,
        "playlist_cur_index": 0,
        "playlist_loop": [
            {
                "title": "Song",
                "artist": "Artist",
                "album": "Album",
                "duration": 123,
                "url": "file:///music/song.flac",
                "artwork_url": "http://example.test/art.jpg",
            }
        ],
        "playlist shuffle": 1,
        "playlist repeat": 2,
        "sync_master": PLAYER_ONE,
        "sync_slaves": f"{PLAYER_TWO}",
    }
    data.update(overrides)
    return data


async def test_players_are_parsed() -> None:
    transport = FakeTransport(
        players=[player(PLAYER_ONE, "Kitchen", "192.0.2.10")]
    )
    client = LyrionClient(transport)

    assert await client.players() == [
        PlayerInfo(
            player_id=PLAYER_ONE,
            name="Kitchen",
            model="Squeezebox Radio",
            model_type="baby",
            firmware="8",
            ip="192.0.2.10",
            connected=True,
        )
    ]


async def test_player_resolves_by_name_and_ip() -> None:
    transport = FakeTransport(
        players=[player(PLAYER_ONE, "Kitchen", "192.0.2.10")]
    )
    client = LyrionClient(transport)

    assert (await client.get_player("kitchen")).player_id == PLAYER_ONE
    assert (await client.get_player("192.0.2.10")).player_id == PLAYER_ONE


async def test_ambiguous_and_unknown_players() -> None:
    transport = FakeTransport(
        players=[
            player(PLAYER_ONE, "Kitchen"),
            player(PLAYER_TWO, "Kitchen Portable"),
        ]
    )
    client = LyrionClient(transport)

    with pytest.raises(AmbiguousPlayerError):
        await client.get_player("kit")

    with pytest.raises(PlayerNotFoundError):
        await client.get_player("garage")


async def test_snapshot_is_parsed() -> None:
    transport = FakeTransport(
        players=[player(PLAYER_ONE, "Kitchen")],
        statuses={PLAYER_ONE: status(**{"mixer volume": -42})},
    )
    client = LyrionClient(transport)

    snapshot = await client.snapshot("Kitchen")

    assert snapshot.player.player_id == PLAYER_ONE
    assert snapshot.power is True
    assert snapshot.mode == "play"
    assert snapshot.volume == 42
    assert snapshot.muted is True
    assert snapshot.position == 12
    assert snapshot.duration == 123
    assert snapshot.playlist_tracks == 1
    assert snapshot.shuffle == "song"
    assert snapshot.repeat == "playlist"
    assert snapshot.sync_group == (PLAYER_ONE, PLAYER_TWO)
    assert snapshot.track is not None
    assert snapshot.track.title == "Song"
    assert snapshot.track.artist == "Artist"
    assert snapshot.track.artwork_url == "http://example.test/art.jpg"


async def test_snapshot_fetches_full_playlist_when_needed() -> None:
    first = {"title": "First"}
    second = {"title": "Second"}
    transport = FakeTransport(
        players=[player(PLAYER_ONE, "Kitchen")],
        statuses={
            PLAYER_ONE: status(
                playlist_loop=[first],
                playlist_cur_index=1,
                playlist_tracks=2,
            )
        },
        full_statuses={
            PLAYER_ONE: status(
                playlist_loop=[first, second],
                playlist_cur_index=1,
                playlist_tracks=2,
            )
        },
    )
    client = LyrionClient(transport)

    snapshot = await client.snapshot("Kitchen")

    assert snapshot.track is not None
    assert snapshot.track.title == "Second"
    assert (
        PLAYER_ONE,
        ("status", "0", "2", "tags:acdIKlNorTuxQ"),
    ) in transport.queries


async def test_basic_playback_commands() -> None:
    transport = FakeTransport(players=[player(PLAYER_ONE, "Kitchen")])
    client = LyrionClient(transport)

    await client.play("Kitchen")
    await client.pause("Kitchen")
    await client.toggle_pause("Kitchen")
    await client.stop("Kitchen")
    await client.next("Kitchen")
    await client.previous("Kitchen")

    assert transport.commands == [
        (PLAYER_ONE, ("play",)),
        (PLAYER_ONE, ("pause", "1")),
        (PLAYER_ONE, ("pause",)),
        (PLAYER_ONE, ("stop",)),
        (PLAYER_ONE, ("playlist", "index", "+1")),
        (PLAYER_ONE, ("playlist", "index", "-1")),
    ]


async def test_volume_and_mute_commands() -> None:
    transport = FakeTransport(
        players=[player(PLAYER_ONE, "Kitchen")],
        statuses={PLAYER_ONE: status(**{"mixer volume": -50})},
    )
    client = LyrionClient(transport)

    await client.set_volume(55, "Kitchen")
    assert await client.change_volume(60, "Kitchen") == 100
    await client.mute(True, "Kitchen")
    await client.unmute("Kitchen")
    await client.toggle_mute("Kitchen")

    assert transport.commands == [
        (PLAYER_ONE, ("mixer", "volume", "55")),
        (PLAYER_ONE, ("mixer", "volume", "100")),
        (PLAYER_ONE, ("mixer", "muting", "1")),
        (PLAYER_ONE, ("mixer", "muting", "0")),
        (PLAYER_ONE, ("mixer", "muting", "0")),
    ]

    with pytest.raises(ValueError):
        await client.set_volume(101, "Kitchen")


async def test_display_seek_sleep_and_random() -> None:
    transport = FakeTransport(players=[player(PLAYER_ONE, "Kitchen")])
    client = LyrionClient(transport)

    await client.show("Hello", "World", 4, "Kitchen")
    await client.seek(30, "Kitchen")
    await client.sleep(600, "Kitchen")
    await client.unsleep("Kitchen")
    await client.random_album("Kitchen")

    assert transport.commands == [
        (PLAYER_ONE, ("display", "Hello", "World", "4")),
        (PLAYER_ONE, ("time", "30")),
        (PLAYER_ONE, ("sleep", "600")),
        (PLAYER_ONE, ("sleep", "0")),
        (PLAYER_ONE, ("randomplay", "albums")),
    ]


async def test_playlist_modes_and_sync() -> None:
    transport = FakeTransport(
        players=[
            player(PLAYER_ONE, "Kitchen"),
            player(PLAYER_TWO, "Office"),
        ]
    )
    client = LyrionClient(transport)

    await client.play_url("http://example.test/a.mp3", "Kitchen")
    await client.play_urls(
        ["http://example.test/a.mp3", "http://example.test/b.mp3"],
        "Kitchen",
    )
    await client.set_shuffle("album", "Kitchen")
    await client.set_repeat("song", "Kitchen")
    await client.sync("Office", "Kitchen")
    await client.unsync("Kitchen")
    await client.clear_playlist("Kitchen")

    assert transport.commands == [
        (PLAYER_ONE, ("playlist", "play", "http://example.test/a.mp3")),
        (PLAYER_ONE, ("playlist", "play", "http://example.test/a.mp3")),
        (PLAYER_ONE, ("playlist", "add", "http://example.test/b.mp3")),
        (PLAYER_ONE, ("playlist", "shuffle", "2")),
        (PLAYER_ONE, ("playlist", "repeat", "1")),
        (PLAYER_ONE, ("sync", PLAYER_TWO)),
        (PLAYER_ONE, ("sync", "-")),
        (PLAYER_ONE, ("playlist", "clear")),
    ]
