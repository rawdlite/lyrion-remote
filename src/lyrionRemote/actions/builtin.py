from __future__ import annotations

import random

from lyrionRemote.actions.errors import InvalidActionArguments
from lyrionRemote.actions.models import (
    Action,
    ActionContext,
    ActionRequest,
    ActionResult,
)
from lyrionRemote.actions.registry import ActionRegistry
from lyrionRemote.actions.sources import resolve_sources
from lyrionRemote.config import collection_value
from lyrionRemote.core.models import PlayerSnapshot

_LMS_COMMANDS = {
    "display",
    "load",
    "mixer",
    "play",
    "playlist",
    "power",
    "randomplay",
    "sleep",
    "sync",
    "time",
}


def _expect_args(
    request: ActionRequest,
    minimum: int,
    maximum: int,
    usage: str,
) -> None:
    count = len(request.args)
    if count < minimum or count > maximum:
        raise InvalidActionArguments(f"Usage: {usage}")


def _parse_int(value: str, name: str) -> int:
    try:
        return int(value)
    except ValueError as exc:
        raise InvalidActionArguments(
            f"{name} must be an integer"
        ) from exc


async def _play(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    if request.args:
        urls = resolve_sources(
            request.args, context.settings
        )
        await context.client.play_urls(
            urls, request.player
        )
    else:
        await context.client.play(request.player)
    return ActionResult()


async def _add(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    _expect_args(request, 1, 1000, "add <url> [url ...]")
    urls = resolve_sources(
        request.args, context.settings
    )
    await context.client.play_urls(
        urls, request.player, mode="add"
    )
    return ActionResult()


async def _insert(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    _expect_args(request, 1, 1000, "insert <url> [url ...]")
    urls = resolve_sources(
        request.args, context.settings
    )
    await context.client.play_urls(
        urls, request.player, mode="insert"
    )
    return ActionResult()


async def _pause(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.pause(request.player)
    return ActionResult()


async def _toggle_pause(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.toggle_pause(request.player)
    return ActionResult()


async def _stop(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.stop(request.player)
    return ActionResult()


async def _next(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.next(request.player)
    return ActionResult()


async def _previous(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.previous(request.player)
    return ActionResult()


async def _power_on(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.power_on(request.player)
    return ActionResult()


async def _power_off(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.power_off(request.player)
    return ActionResult()


async def _volume(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    _expect_args(request, 1, 1, "volume <0-100>")
    volume = _parse_int(request.args[0], "Volume")
    if not 0 <= volume <= 100:
        raise InvalidActionArguments(
            "Volume must be between 0 and 100"
        )
    await context.client.set_volume(volume, request.player)
    return ActionResult(
        message=f"Volume set to {volume}", data=volume
    )


async def _volume_up(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    _expect_args(request, 0, 1, "volume_up [step]")
    step = (
        _parse_int(request.args[0], "Step")
        if request.args
        else 5
    )
    if step < 0:
        raise InvalidActionArguments(
            "Step must be zero or greater"
        )
    volume = await context.client.change_volume(
        step, request.player
    )
    return ActionResult(
        message=f"Volume set to {volume}", data=volume
    )


async def _volume_down(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    _expect_args(request, 0, 1, "volume_down [step]")
    step = (
        _parse_int(request.args[0], "Step")
        if request.args
        else 5
    )
    if step < 0:
        raise InvalidActionArguments(
            "Step must be zero or greater"
        )
    volume = await context.client.change_volume(
        -step, request.player
    )
    return ActionResult(
        message=f"Volume set to {volume}", data=volume
    )


async def _mute(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.mute(True, request.player)
    return ActionResult()


async def _unmute(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.unmute(request.player)
    return ActionResult()


async def _toggle_mute(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.toggle_mute(request.player)
    return ActionResult()


async def _seek(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    _expect_args(request, 1, 1, "seek <seconds>")
    position = _parse_int(request.args[0], "Position")
    if position < 0:
        raise InvalidActionArguments(
            "Position must be zero or greater"
        )
    await context.client.seek(position, request.player)
    return ActionResult()


async def _show(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    _expect_args(
        request,
        1,
        3,
        "show <line1> [line2] [duration]",
    )
    line1 = request.args[0]
    line2 = request.args[1] if len(request.args) > 1 else ""
    duration = (
        _parse_int(request.args[2], "Duration")
        if len(request.args) > 2
        else 4
    )
    if duration < 0:
        raise InvalidActionArguments(
            "Duration must be zero or greater"
        )
    await context.client.show(
        line1, line2, duration, request.player
    )
    return ActionResult()


async def _sleep(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    _expect_args(request, 0, 1, "sleep [minutes]")
    minutes = (
        _parse_int(request.args[0], "Minutes")
        if request.args
        else 30
    )
    if minutes < 0:
        raise InvalidActionArguments(
            "Minutes must be zero or greater"
        )
    await context.client.sleep(minutes * 60, request.player)
    return ActionResult(
        message=f"Sleep set to {minutes} minutes"
    )


async def _unsleep(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.unsleep(request.player)
    return ActionResult()


async def _random(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.random_album(request.player)
    return ActionResult()


async def _players(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    players = await context.client.players()
    return ActionResult(data=players)


async def _get_players(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    players = await context.client.players()
    return ActionResult(
        message="\n".join(player.name for player in players),
        data=players,
    )


async def _status(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    snapshots = await context.client.snapshots()
    return ActionResult(data=snapshots)


def _now_playing_text(snapshot: PlayerSnapshot) -> str:
    player_name = snapshot.player.name
    if snapshot.power is False:
        return f"{player_name}: off"

    track = snapshot.track
    if track is None:
        mode = snapshot.mode or "idle"
        return f"{player_name}: {mode}"

    title = track.title or track.url or "unknown track"
    text = (
        f"{track.artist} - {title}"
        if track.artist
        else title
    )
    if snapshot.mode == "pause":
        text = f"[paused] {text}"
    elif snapshot.mode == "stop":
        text = f"[stopped] {text}"
    return text


async def _info(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    snapshot = await context.client.snapshot(request.player)
    return ActionResult(data=snapshot)


async def _now(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    snapshot = await context.client.snapshot(request.player)
    return ActionResult(
        message=_now_playing_text(snapshot)
    )


async def _choice(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    names = sorted(context.settings.collections())
    return ActionResult(data=names)


async def _play_choice(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    _expect_args(
        request, 1, 1, "play_choice <collection>"
    )
    try:
        collection = collection_value(
            context.settings, request.args[0]
        )
    except KeyError as exc:
        raise InvalidActionArguments(str(exc)) from exc

    if isinstance(collection, str):
        await context.client.play_url(
            collection, request.player
        )
        return ActionResult()

    if not isinstance(collection, list) or not collection:
        raise InvalidActionArguments(
            f"Collection {request.args[0]!r} is empty"
        )

    first = collection[0]
    if isinstance(first, str) and first in _LMS_COMMANDS:
        await context.client.raw_command(
            collection, request.player
        )
        return ActionResult()

    selected = random.choice(collection)
    if isinstance(selected, str):
        await context.client.play_url(
            selected, request.player
        )
    elif isinstance(selected, list):
        await context.client.raw_command(
            selected, request.player
        )
    else:
        raise InvalidActionArguments(
            f"Invalid collection entry: {selected!r}"
        )
    return ActionResult()


async def _shuffle(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.set_shuffle("song", request.player)
    return ActionResult()


async def _unshuffle(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.set_shuffle("none", request.player)
    return ActionResult()


async def _toggle_shuffle(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    snapshot = await context.client.snapshot(request.player)
    target = "none" if snapshot.shuffle != "none" else "song"
    await context.client.set_shuffle(target, request.player)
    return ActionResult()


async def _repeat(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    _expect_args(
        request, 1, 1, "repeat <none|song|playlist>"
    )
    mode = request.args[0]
    if mode not in ("none", "song", "playlist"):
        raise InvalidActionArguments(
            "Repeat mode must be none, song, or playlist"
        )
    await context.client.set_repeat(mode, request.player)
    return ActionResult()


async def _sync(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    _expect_args(request, 1, 1, "sync <player>")
    await context.client.sync(
        request.args[0], request.player
    )
    return ActionResult()


async def _unsync(
    context: ActionContext, request: ActionRequest
) -> ActionResult:
    await context.client.unsync(request.player)
    return ActionResult()


def build_default_registry() -> ActionRegistry:
    registry = ActionRegistry()
    for action in (
        Action("play", "play the current playlist or URLs", _play, usage="[url ...]"),
        Action("add", "add URLs to the playlist", _add, usage="<url> [url ...]"),
        Action("insert", "insert URLs next in the playlist", _insert, usage="<url> [url ...]"),
        Action("pause", "pause playback", _pause),
        Action("toggle_pause", "toggle playback", _toggle_pause, aliases=("toggle",)),
        Action("stop", "stop playback", _stop),
        Action("next", "skip to the next track", _next, aliases=("skip",)),
        Action("previous", "return to the previous track", _previous, aliases=("prev",)),
        Action("power_on", "turn the player on", _power_on, aliases=("on", "turn_on")),
        Action("power_off", "turn the player off", _power_off, aliases=("off", "turn_off")),
        Action("volume", "set volume to 0-100", _volume, usage="<0-100>"),
        Action("volume_up", "increase volume", _volume_up, usage="[step]"),
        Action("volume_down", "decrease volume", _volume_down, usage="[step]"),
        Action("mute", "mute the player", _mute),
        Action("unmute", "unmute the player", _unmute),
        Action("toggle_mute", "toggle mute", _toggle_mute),
        Action("seek", "seek within the current track", _seek, usage="<seconds>"),
        Action("show", "show text on the player display", _show, usage="<line1> [line2] [duration]"),
        Action("sleep", "set the sleep timer", _sleep, usage="[minutes]"),
        Action("unsleep", "clear the sleep timer", _unsleep),
        Action("random", "play a random album", _random, aliases=("random_album",)),
        Action("players", "list players", _players),
        Action("get_players", "list player names", _get_players),
        Action("status", "show player status", _status),
        Action("info", "show one player's status", _info),
        Action("now", "show the current track", _now, aliases=("nowplaying",)),
        Action("choice", "list URL collections", _choice, aliases=("urls",)),
        Action("play_choice", "play a URL collection", _play_choice, usage="<collection>"),
        Action("shuffle", "enable shuffle", _shuffle),
        Action("unshuffle", "disable shuffle", _unshuffle),
        Action("toggle_shuffle", "toggle shuffle", _toggle_shuffle),
        Action("repeat", "set repeat mode", _repeat, usage="<none|song|playlist>"),
        Action("sync", "sync to another player", _sync, usage="<player>"),
        Action("unsync", "leave the current sync group", _unsync),
    ):
        registry.register(action)
    return registry
