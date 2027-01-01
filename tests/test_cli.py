from __future__ import annotations

import json
from typing import Any

from lyrionRemote import cli
from lyrionRemote.actions import ActionResult
from lyrionRemote.config import Settings
from lyrionRemote.core import PlayerInfo, PlayerSnapshot


class FakeTransport:
    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs
        self.commands: list[tuple[str | None, tuple[str, ...]]] = []

    async def connect(self) -> None:
        pass

    async def close(self) -> None:
        pass

    async def query(
        self, player_id: str | None, *command: str
    ) -> dict[str, Any]:
        if command == ("players", "status"):
            return {
                "players_loop": [
                    {
                        "playerid": "p1",
                        "name": "Kitchen",
                        "player_connected": 1,
                    }
                ]
            }
        if command[:2] == ("status", "-"):
            return {
                "player_connected": 1,
                "power": 1,
                "mode": "play",
                "mixer volume": 20,
            }
        raise AssertionError(f"Unexpected query: {command}")

    async def command(
        self, player_id: str | None, *command: str
    ) -> None:
        self.commands.append((player_id, command))


def test_parser_lists_show() -> None:
    parser = cli.build_parser()

    assert "show <line1> [line2] [duration]" in parser.format_help()


def test_print_result_json(capsys) -> None:
    snapshot = PlayerSnapshot(
        player=PlayerInfo(
            player_id="p1", name="Kitchen"
        )
    )

    cli.print_result(ActionResult(data=snapshot), True)

    payload = json.loads(capsys.readouterr().out)
    assert payload["player"]["name"] == "Kitchen"


async def test_async_main_executes_play(
    monkeypatch, capsys
) -> None:
    settings = Settings(
        general={
            "server": "127.0.0.1",
            "player": "Kitchen",
        }
    )
    transport = FakeTransport()

    monkeypatch.setattr(
        cli, "load_settings", lambda *args, **kwargs: settings
    )
    monkeypatch.setattr(
        cli,
        "PysqueezeboxTransport",
        lambda **kwargs: transport,
    )

    code = await cli.async_main(["play"])

    assert code == 0
    assert transport.commands == [("p1", ("play",))]
    assert capsys.readouterr().out == ""


async def test_async_main_show(
    monkeypatch, capsys
) -> None:
    settings = Settings(
        general={
            "server": "127.0.0.1",
            "player": "Kitchen",
        }
    )
    transport = FakeTransport()

    monkeypatch.setattr(
        cli, "load_settings", lambda *args, **kwargs: settings
    )
    monkeypatch.setattr(
        cli,
        "PysqueezeboxTransport",
        lambda **kwargs: transport,
    )

    code = await cli.async_main(
        ["show", "Hello", "World"]
    )

    assert code == 0
    assert transport.commands == [
        ("p1", ("display", "Hello", "World", "4"))
    ]
    assert capsys.readouterr().out == ""
