from __future__ import annotations

import pytest

from lyrionRemote.actions import (
    ActionContext,
    InvalidActionArguments,
    UnknownActionError,
    build_default_registry,
)
from lyrionRemote.config import Settings
from lyrionRemote.core import (
    PlayerInfo,
    PlayerSnapshot,
    Track,
)


class FakeClient:
    def __init__(self, shuffle: str = "none") -> None:
        self.calls: list[tuple[object, ...]] = []
        self.shuffle = shuffle
        self.now_snapshot: PlayerSnapshot | None = None

    async def play(self, player=None):
        self.calls.append(("play", player))

    async def play_url(self, url, player=None, mode="play"):
        self.calls.append(("play_url", url, player, mode))

    async def play_urls(self, urls, player=None, mode="play"):
        self.calls.append(("play_urls", tuple(urls), player, mode))

    async def raw_command(self, command, player=None):
        self.calls.append(("raw_command", tuple(command), player))

    async def pause(self, player=None):
        self.calls.append(("pause", player))

    async def toggle_pause(self, player=None):
        self.calls.append(("toggle_pause", player))

    async def stop(self, player=None):
        self.calls.append(("stop", player))

    async def next(self, player=None):
        self.calls.append(("next", player))

    async def previous(self, player=None):
        self.calls.append(("previous", player))

    async def power_on(self, player=None):
        self.calls.append(("power_on", player))

    async def power_off(self, player=None):
        self.calls.append(("power_off", player))

    async def set_volume(self, volume, player=None):
        self.calls.append(("set_volume", volume, player))

    async def change_volume(self, delta, player=None):
        self.calls.append(("change_volume", delta, player))
        return 50

    async def mute(self, muted=True, player=None):
        self.calls.append(("mute", muted, player))

    async def unmute(self, player=None):
        self.calls.append(("unmute", player))

    async def toggle_mute(self, player=None):
        self.calls.append(("toggle_mute", player))

    async def seek(self, position, player=None):
        self.calls.append(("seek", position, player))

    async def show(self, line1, line2="", duration=4, player=None):
        self.calls.append(
            ("show", line1, line2, duration, player)
        )

    async def sleep(self, seconds, player=None):
        self.calls.append(("sleep", seconds, player))

    async def unsleep(self, player=None):
        self.calls.append(("unsleep", player))

    async def random_album(self, player=None):
        self.calls.append(("random_album", player))

    async def players(self):
        self.calls.append(("players",))
        return [
            PlayerInfo(player_id="p1", name="Kitchen")
        ]

    async def snapshots(self):
        self.calls.append(("snapshots",))
        return [
            PlayerSnapshot(
                player=PlayerInfo(
                    player_id="p1", name="Kitchen"
                )
            )
        ]

    async def snapshot(self, player=None):
        self.calls.append(("snapshot", player))
        if self.now_snapshot is not None:
            return self.now_snapshot
        return PlayerSnapshot(
            player=PlayerInfo(
                player_id="p1", name="Kitchen"
            ),
            shuffle=self.shuffle,
        )

    async def set_shuffle(self, shuffle, player=None):
        self.calls.append(
            ("set_shuffle", shuffle, player)
        )
        self.shuffle = shuffle

    async def set_repeat(self, repeat, player=None):
        self.calls.append(("set_repeat", repeat, player))

    async def sync(self, other_player, player=None):
        self.calls.append(("sync", other_player, player))

    async def unsync(self, player=None):
        self.calls.append(("unsync", player))


def settings() -> Settings:
    return Settings(
        general={"server": "127.0.0.1"},
        urls={"Radio": "http://example.test/radio"},
        url_entries=[
            {
                "name": "Jazz",
                "value": ["playlist", "play", "Jazz"],
            }
        ],
    )


def context(client: FakeClient) -> ActionContext:
    return ActionContext(client=client, settings=settings())


async def test_registry_exposes_show_and_aliases() -> None:
    registry = build_default_registry()

    assert "show" in registry.names()
    assert registry.get("prev").name == "previous"
    assert "show <line1>" in registry.help_text()

    with pytest.raises(UnknownActionError):
        registry.get("does_not_exist")


async def test_play_action_with_and_without_urls() -> None:
    client = FakeClient()
    registry = build_default_registry()
    ctx = context(client)

    await registry.execute(
        "play",
        ctx,
        ("http://example.test/a", "http://example.test/b"),
        "Kitchen",
    )
    await registry.execute("play", ctx, (), "Kitchen")

    assert client.calls == [
        (
            "play_urls",
            (
                "http://example.test/a",
                "http://example.test/b",
            ),
            "Kitchen",
            "play",
        ),
        ("play", "Kitchen"),
    ]


async def test_play_action_resolves_local_path(
    tmp_path,
) -> None:
    song = tmp_path / "a.mp3"
    song.write_bytes(b"audio")
    client = FakeClient()
    registry = build_default_registry()
    ctx = ActionContext(
        client=client,
        settings=Settings(
            general={
                "server": "127.0.0.1",
                "music_path": tmp_path,
                "server_music_path": "/music",
            }
        ),
    )

    await registry.execute(
        "play", ctx, (str(song),), "Kitchen"
    )

    assert client.calls == [
        (
            "play_urls",
            ("file:///music/a.mp3",),
            "Kitchen",
            "play",
        )
    ]


async def test_show_action_is_preserved() -> None:
    client = FakeClient()
    registry = build_default_registry()
    ctx = context(client)

    await registry.execute(
        "show", ctx, ("Hello", "World"), "Kitchen"
    )
    await registry.execute(
        "show", ctx, ("Only", "Line", "7"), "Kitchen"
    )

    assert client.calls == [
        ("show", "Hello", "World", 4, "Kitchen"),
        ("show", "Only", "Line", 7, "Kitchen"),
    ]


async def test_volume_validation() -> None:
    client = FakeClient()
    registry = build_default_registry()
    ctx = context(client)

    await registry.execute("volume", ctx, ("55",), "Kitchen")

    assert client.calls == [
        ("set_volume", 55, "Kitchen")
    ]

    with pytest.raises(InvalidActionArguments):
        await registry.execute("volume", ctx, ("101",), "Kitchen")

    with pytest.raises(InvalidActionArguments):
        await registry.execute(
            "volume", ctx, ("loud",), "Kitchen"
        )


async def test_choices_and_play_choice() -> None:
    client = FakeClient()
    registry = build_default_registry()
    ctx = context(client)

    result = await registry.execute("choice", ctx)
    assert result.data == ["Jazz", "Radio"]

    await registry.execute(
        "play_choice", ctx, ("Radio",), "Kitchen"
    )
    await registry.execute(
        "play_choice", ctx, ("Jazz",), "Kitchen"
    )

    assert client.calls == [
        (
            "play_url",
            "http://example.test/radio",
            "Kitchen",
            "play",
        ),
        (
            "raw_command",
            ("playlist", "play", "Jazz"),
            "Kitchen",
        ),
    ]


async def test_toggle_shuffle() -> None:
    client = FakeClient(shuffle="none")
    registry = build_default_registry()
    ctx = context(client)

    await registry.execute("toggle_shuffle", ctx, (), "Kitchen")
    await registry.execute("toggle_shuffle", ctx, (), "Kitchen")

    assert client.calls == [
        ("snapshot", "Kitchen"),
        ("set_shuffle", "song", "Kitchen"),
        ("snapshot", "Kitchen"),
        ("set_shuffle", "none", "Kitchen"),
    ]


async def test_now_formats_active_track() -> None:
    client = FakeClient()
    client.now_snapshot = PlayerSnapshot(
        player=PlayerInfo(
            player_id="p1", name="Kitchen"
        ),
        power=True,
        mode="play",
        track=Track(
            artist="Artist", title="Song"
        ),
    )
    registry = build_default_registry()
    ctx = context(client)

    result = await registry.execute(
        "now", ctx, (), "Kitchen"
    )

    assert result.message == "Artist - Song"
    assert client.calls == [("snapshot", "Kitchen")]


async def test_now_formats_paused_and_stopped_states() -> None:
    client = FakeClient()
    registry = build_default_registry()
    ctx = context(client)

    client.now_snapshot = PlayerSnapshot(
        player=PlayerInfo(
            player_id="p1", name="Kitchen"
        ),
        power=True,
        mode="pause",
        track=Track(
            artist="Artist", title="Song"
        ),
    )
    paused = await registry.execute(
        "now", ctx, (), "Kitchen"
    )

    client.now_snapshot = PlayerSnapshot(
        player=PlayerInfo(
            player_id="p1", name="Kitchen"
        ),
        power=True,
        mode="stop",
    )
    stopped = await registry.execute(
        "now", ctx, (), "Kitchen"
    )

    assert paused.message == "[paused] Artist - Song"
    assert stopped.message == "Kitchen: stop"


async def test_status_and_info_return_models() -> None:
    client = FakeClient()
    registry = build_default_registry()
    ctx = context(client)

    status = await registry.execute("status", ctx)
    info = await registry.execute("info", ctx, (), "Kitchen")
    names = await registry.execute("get_players", ctx)

    assert status.data[0].player.name == "Kitchen"
    assert info.data.player.name == "Kitchen"
    assert names.message == "Kitchen"
