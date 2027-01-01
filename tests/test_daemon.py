from __future__ import annotations

import asyncio

import pytest

from lyrionRemote.actions import ActionError, build_default_registry
from lyrionRemote.config import Settings
from lyrionRemote.daemon import (
    ButtonEvent,
    RemoteDaemon,
    RotaryEvent,
    SelectEvent,
    parse_action_spec,
)


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ...]] = []

    async def pause(self, player=None):
        self.calls.append(("pause", player))

    async def play_url(self, url, player=None, mode="play"):
        self.calls.append(("play_url", url, player, mode))

    async def raw_command(self, command, player=None):
        self.calls.append(("raw_command", tuple(command), player))


class FakeDisplay:
    def __init__(self) -> None:
        self.shown: list[str] = []
        self.cleared = False
        self.closed = False

    def show(self, text: str) -> None:
        self.shown.append(text)

    def clear(self) -> None:
        self.cleared = True

    def close(self) -> None:
        self.closed = True


class FakeIndicator:
    def __init__(self) -> None:
        self.states: list[str] = []
        self.closed = False

    def set(self, state: str) -> None:
        self.states.append(state)

    def close(self) -> None:
        self.closed = True


def settings() -> Settings:
    return Settings(
        general={
            "server": "127.0.0.1",
            "player": "Kitchen",
        },
        button_actions={
            "ob1": "uv run lmscommander pause",
        },
        urls={"Radio": "http://example.test/radio"},
    )


class FakeInput:
    def __init__(self) -> None:
        self.started = False
        self.closed = False

    def start(self) -> None:
        self.started = True

    def close(self) -> None:
        self.closed = True


def make_daemon(client: FakeClient):
    display = FakeDisplay()
    indicator = FakeIndicator()
    daemon = RemoteDaemon(
        client=client,
        settings=settings(),
        registry=build_default_registry(),
        display=display,
        indicator=indicator,
    )
    return daemon, display, indicator


def test_parse_action_spec() -> None:
    assert parse_action_spec("uv run lmscommander pause") == (
        "pause",
        (),
    )
    assert parse_action_spec("lyrion-remote volume 30") == (
        "volume",
        ("30",),
    )
    assert parse_action_spec("play http://example.test/a") == (
        "play",
        ("http://example.test/a",),
    )

    with pytest.raises(ActionError):
        parse_action_spec("")


async def test_button_event_runs_configured_action() -> None:
    client = FakeClient()
    daemon, display, indicator = make_daemon(client)

    await daemon.handle_event(ButtonEvent("ob1"))

    assert client.calls == [("pause", None)]
    assert display.shown == ["pause"]
    assert indicator.states == ["busy", "idle"]


async def test_rotary_and_select_choose_collection() -> None:
    client = FakeClient()
    daemon, display, _ = make_daemon(client)
    changes: list[str] = []
    daemon.on_choice_changed = changes.append

    await daemon.handle_event(RotaryEvent(1))
    await daemon.handle_event(SelectEvent())

    assert display.shown == ["Radio", "Radio"]
    assert changes == ["Radio", "Radio"]
    assert client.calls == [
        (
            "play_url",
            "http://example.test/radio",
            None,
            "play",
        )
    ]


async def test_daemon_run_starts_and_stops_hardware() -> None:
    client = FakeClient()
    daemon, display, indicator = make_daemon(client)
    buttons = FakeInput()
    rotary = FakeInput()
    daemon.buttons = buttons
    daemon.rotary = rotary

    task = asyncio.create_task(daemon.run())
    await asyncio.sleep(0)
    daemon.stop()
    await task

    assert buttons.started is True
    assert rotary.started is True
    assert buttons.closed is True
    assert rotary.closed is True
    assert display.shown == ["Ready"]
    assert display.cleared is True
    assert display.closed is True
    assert indicator.closed is True


async def test_chooser_buttons() -> None:
    client = FakeClient()
    daemon, display, _ = make_daemon(client)

    await daemon.handle_event(ButtonEvent("chooser_next"))
    await daemon.handle_event(ButtonEvent("chooser_select"))

    assert display.shown == ["Radio", "Radio"]
    assert client.calls == [
        (
            "play_url",
            "http://example.test/radio",
            None,
            "play",
        )
    ]
