from __future__ import annotations

import argparse
import asyncio
import logging
import signal
import sys
from collections.abc import Sequence
from pathlib import Path

from lyrionRemote.actions import ActionError, build_default_registry
from lyrionRemote.cli import configure_logging
from lyrionRemote.config import ConfigError, load_settings
from lyrionRemote.core import LyrionClient, LyrionError, PysqueezeboxTransport
from lyrionRemote.daemon import RemoteDaemon
from lyrionRemote.ha import (
    MqttBridge,
    MqttUnavailableError,
    PahoMqttClient,
)
from lyrionRemote.hardware import (
    create_button_input,
    create_display,
    create_indicator,
    create_rotary_encoder,
)

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the lyrion-remote GPIO daemon"
    )
    parser.add_argument(
        "-p",
        "--player",
        help="default player id, name, or IP address",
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
    return parser


async def async_main(
    argv: Sequence[str] | None = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        settings = load_settings(
            args.config, args.urls_config
        )
    except ConfigError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    updates = {}
    if args.server is not None:
        updates["server"] = args.server
    if args.port is not None:
        updates["port"] = args.port
    if updates:
        settings = settings.model_copy(
            update={
                "general": settings.general.model_copy(
                    update=updates
                )
            }
        )

    configure_logging(
        args.verbose,
        args.debug or settings.general.debug,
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
    registry = build_default_registry()
    display = create_display(settings)
    indicator = create_indicator(settings)
    daemon = RemoteDaemon(
        client=client,
        settings=settings,
        registry=registry,
        display=display,
        indicator=indicator,
    )
    loop = asyncio.get_running_loop()
    bridge: MqttBridge | None = None

    async def run_scheduled(
        action: str,
        action_args: tuple[str, ...],
        player: str | None = None,
        display_text: str | None = None,
    ) -> None:
        try:
            await daemon.execute_action(
                action,
                action_args,
                player,
                display_text,
            )
        except (ActionError, LyrionError, ValueError) as exc:
            logger.warning(
                "Scheduled action failed: %s", exc
            )
            if bridge is not None:
                bridge.publish_status("error")

    def schedule_select(name: str) -> None:
        if bridge is not None:
            bridge.publish_collection(name)
        loop.call_soon_threadsafe(
            lambda: asyncio.create_task(
                run_scheduled(
                    "play_choice",
                    (name,),
                    display_text=name,
                )
            )
        )

    def schedule_command(
        action: str,
        action_args: tuple[str, ...],
        player: str | None,
    ) -> None:
        loop.call_soon_threadsafe(
            lambda: asyncio.create_task(
                run_scheduled(
                    action, action_args, player
                )
            )
        )

    def on_button(name: str) -> None:
        if bridge is not None:
            bridge.publish_button(name)
        daemon.on_button(name)

    if settings.mqtt.enabled:
        bridge = MqttBridge(
            settings.mqtt,
            button_names=settings.button_actions.keys(),
            collections=settings.collections().keys(),
            on_select=schedule_select,
            on_command=schedule_command,
        )
        mqtt_client = PahoMqttClient(settings.mqtt)
        bridge.attach_client(mqtt_client)

    daemon.buttons = create_button_input(
        settings, on_button
    )
    daemon.rotary = create_rotary_encoder(
        settings, daemon.on_rotate, daemon.on_select
    )

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, daemon.stop)
        except NotImplementedError:
            pass

    try:
        async with client:
            if bridge is not None:
                try:
                    bridge.start()
                except (
                    MqttUnavailableError,
                    OSError,
                ) as exc:
                    logger.warning(
                        "MQTT bridge disabled: %s", exc
                    )
                    bridge.stop()
                    bridge = None
                else:
                    daemon.on_choice_changed = (
                        bridge.publish_collection
                    )
            await daemon.run()
    except (ActionError, LyrionError) as exc:
        if bridge is not None:
            bridge.publish_status("error")
        logger.exception("GPIO daemon failed")
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        if bridge is not None:
            bridge.stop()

    return 0


def main(argv: Sequence[str] | None = None) -> None:
    raise SystemExit(asyncio.run(async_main(argv)))


if __name__ == "__main__":
    main()
