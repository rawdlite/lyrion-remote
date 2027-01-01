from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from collections.abc import Sequence
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from lyrionRemote.actions import (
    ActionError,
    ActionContext,
    ActionResult,
    build_default_registry,
)
from lyrionRemote.config import (
    ConfigError,
    Settings,
    load_settings,
)
from lyrionRemote.core import (
    LyrionClient,
    LyrionError,
    PlayerInfo,
    PlayerSnapshot,
    PysqueezeboxTransport,
)

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    registry = build_default_registry()
    parser = argparse.ArgumentParser(
        description="Control Lyrion / Logitech Media Server",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "action",
        metavar="ACTION",
        help="action to run:\n" + registry.help_text(),
    )
    parser.add_argument(
        "args",
        metavar="ARGS",
        nargs="*",
        help="action arguments",
    )
    parser.add_argument(
        "-p",
        "--player",
        help="player id, name, or IP address",
    )
    parser.add_argument(
        "-s",
        "--server",
        help="override the configured LMS host",
    )
    parser.add_argument(
        "--port",
        type=int,
        help="override the configured LMS port",
    )
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        help="path to config.toml",
    )
    parser.add_argument(
        "--urls-config",
        type=Path,
        help="path to urls.conf",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="increase log verbosity",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="enable debug logging",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        help="directory for debug log files",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="output structured data as JSON",
    )
    return parser


def configure_logging(
    verbose: int, debug: bool, log_dir: Path | None
) -> None:
    level = logging.WARNING
    if verbose:
        level = logging.INFO
    if debug or verbose >= 2:
        level = logging.DEBUG

    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if not (debug or verbose >= 2):
        return

    directory = log_dir or Path("/tmp")
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(
            directory / "lyrion-remote.log"
        )
        handler.setLevel(logging.DEBUG)
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s %(name)s: %(message)s"
            )
        )
        logging.getLogger().addHandler(handler)
    except OSError as exc:
        print(
            f"Warning: could not write log file to {directory}: {exc}",
            file=sys.stderr,
        )


def _jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return _jsonable(asdict(value))
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {
            str(key): _jsonable(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(item) for item in value]
    return value


def format_snapshot(snapshot: PlayerSnapshot) -> str:
    player = snapshot.player
    parts = [player.name]
    if snapshot.power is not None:
        parts.append("on" if snapshot.power else "off")
    if snapshot.mode:
        parts.append(snapshot.mode)
    if snapshot.track:
        track = " - ".join(
            part
            for part in (
                snapshot.track.artist,
                snapshot.track.title,
            )
            if part
        )
        if track:
            parts.append(track)
    if snapshot.volume is not None:
        volume = f"vol {snapshot.volume}"
        if snapshot.muted:
            volume += " muted"
        parts.append(volume)
    if snapshot.position is not None:
        parts.append(f"{snapshot.position}s")
    return " | ".join(parts)


def format_player(player: PlayerInfo) -> str:
    parts = [player.name, f"({player.player_id})"]
    if player.model:
        parts.append(player.model)
    if not player.connected:
        parts.append("disconnected")
    return " ".join(parts)


def print_result(result: ActionResult, as_json: bool) -> None:
    if as_json:
        payload = (
            result.data
            if result.data is not None
            else result.message
        )
        print(
            json.dumps(
                _jsonable(payload),
                indent=2,
                ensure_ascii=False,
            )
        )
        return

    if result.message:
        print(result.message)
        return

    data = result.data
    if data is None:
        return
    if isinstance(data, PlayerSnapshot):
        print(format_snapshot(data))
        return
    if isinstance(data, PlayerInfo):
        print(format_player(data))
        return
    if isinstance(data, list):
        for item in data:
            if isinstance(item, PlayerSnapshot):
                print(format_snapshot(item))
            elif isinstance(item, PlayerInfo):
                print(format_player(item))
            else:
                print(item)
        return
    print(data)


def _settings_with_overrides(
    settings: Settings,
    server: str | None,
    port: int | None,
) -> Settings:
    updates: dict[str, Any] = {}
    if server is not None:
        updates["server"] = server
    if port is not None:
        updates["port"] = port
    if not updates:
        return settings

    general = settings.general.model_copy(update=updates)
    return settings.model_copy(update={"general": general})


async def async_main(
    argv: Sequence[str] | None = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    registry = build_default_registry()

    try:
        registry.get(args.action)
    except ActionError as exc:
        parser.error(str(exc))

    try:
        settings = load_settings(
            args.config, args.urls_config
        )
    except ConfigError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    settings = _settings_with_overrides(
        settings, args.server, args.port
    )
    configure_logging(
        args.verbose,
        args.debug,
        args.log_dir or settings.general.log_dir,
    )

    transport = PysqueezeboxTransport(
        host=settings.general.server,
        port=settings.general.port,
        username=settings.general.username,
        password=settings.general.password,
        https=settings.general.https,
    )
    client = LyrionClient(
        transport,
        default_player=args.player
        or settings.general.player,
    )
    context = ActionContext(
        client=client, settings=settings
    )

    try:
        async with client:
            result = await registry.execute(
                args.action,
                context,
                args.args,
            )
    except (ActionError, LyrionError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130

    print_result(result, args.json)
    return 0


def main(argv: Sequence[str] | None = None) -> None:
    raise SystemExit(asyncio.run(async_main(argv)))


if __name__ == "__main__":
    main()
