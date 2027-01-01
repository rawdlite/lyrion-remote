from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from typing import Any

from lyrionRemote.config import MqttConfig
from lyrionRemote.ha.errors import MqttUnavailableError
from lyrionRemote.ha.protocols import MqttClient


def _sanitize(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", value)


class MqttBridge:
    def __init__(
        self,
        settings: MqttConfig,
        button_names: Iterable[str],
        collections: Iterable[str],
        on_select: Callable[[str], None] | None = None,
        on_command: (
            Callable[[str, tuple[str, ...], str | None], None]
            | None
        ) = None,
    ) -> None:
        self.settings = settings
        self.button_names = sorted(set(button_names))
        self.collections = sorted(set(collections))
        self.on_select = on_select
        self.on_command = on_command
        self.client: MqttClient | None = None

        self.node_id = (
            f"lyrion_remote_{_sanitize(settings.instance)}"
        )
        self.availability_topic = (
            f"{settings.topic_prefix}/availability"
        )
        self.button_state_topic = (
            f"{settings.topic_prefix}/button/state"
        )
        self.collection_state_topic = (
            f"{settings.topic_prefix}/collection/state"
        )
        self.collection_command_topic = (
            f"{settings.topic_prefix}/collection/set"
        )
        self.status_topic = (
            f"{settings.topic_prefix}/status/state"
        )
        self.command_topic = (
            f"{settings.topic_prefix}/command"
        )

    def attach_client(self, client: MqttClient) -> None:
        self.client = client

    def _require_client(self) -> MqttClient:
        if self.client is None:
            raise MqttUnavailableError(
                "MQTT client is not attached"
            )
        return self.client

    def start(self) -> None:
        client = self._require_client()
        client.on_connect = self.on_connected
        client.on_message = self.handle_message
        client.connect()

    def stop(self) -> None:
        if self.client is None:
            return
        self.publish_offline()
        self.client.disconnect()

    def on_connected(self) -> None:
        client = self._require_client()
        client.subscribe(self.collection_command_topic)
        client.subscribe(self.command_topic)
        self.publish_discovery()
        self.publish_online()
        self.publish_status("ready")

    def _device(self) -> dict[str, Any]:
        return {
            "identifiers": [
                f"lyrion_remote_{_sanitize(self.settings.instance)}"
            ],
            "name": self.settings.device_name,
            "manufacturer": "lyrion-remote",
            "model": "Lyrion Remote",
        }

    def _discovery_topic(
        self, component: str, object_id: str
    ) -> str:
        return (
            f"{self.settings.discovery_prefix}/{component}/"
            f"{self.node_id}/{object_id}/config"
        )

    def publish_discovery(self) -> None:
        client = self._require_client()
        device = self._device()

        if self.button_names:
            client.publish(
                self._discovery_topic("event", "button"),
                json.dumps(
                    {
                        "name": "Button",
                        "unique_id": (
                            f"{self.node_id}_button"
                        ),
                        "state_topic": (
                            self.button_state_topic
                        ),
                        "event_types": self.button_names,
                        "availability_topic": (
                            self.availability_topic
                        ),
                        "payload_available": "online",
                        "payload_not_available": "offline",
                        "icon": "mdi:remote",
                        "device": device,
                    }
                ),
                retain=True,
            )

        if self.collections:
            client.publish(
                self._discovery_topic(
                    "select", "collection"
                ),
                json.dumps(
                    {
                        "name": "Collection",
                        "unique_id": (
                            f"{self.node_id}_collection"
                        ),
                        "command_topic": (
                            self.collection_command_topic
                        ),
                        "state_topic": (
                            self.collection_state_topic
                        ),
                        "options": self.collections,
                        "availability_topic": (
                            self.availability_topic
                        ),
                        "payload_available": "online",
                        "payload_not_available": "offline",
                        "icon": "mdi:playlist-music",
                        "device": device,
                    }
                ),
                retain=True,
            )

        client.publish(
            self._discovery_topic("sensor", "status"),
            json.dumps(
                {
                    "name": "Status",
                    "unique_id": f"{self.node_id}_status",
                    "state_topic": self.status_topic,
                    "availability_topic": (
                        self.availability_topic
                    ),
                    "payload_available": "online",
                    "payload_not_available": "offline",
                    "icon": "mdi:remote",
                    "device": device,
                }
            ),
            retain=True,
        )

    def publish_online(self) -> None:
        self._require_client().publish(
            self.availability_topic, "online", retain=True
        )

    def publish_offline(self) -> None:
        self._require_client().publish(
            self.availability_topic, "offline", retain=True
        )

    def publish_status(self, status: str) -> None:
        self._require_client().publish(
            self.status_topic, status, retain=True
        )

    def publish_button(self, name: str) -> None:
        self._require_client().publish(
            self.button_state_topic,
            json.dumps({"event_type": name}),
        )

    def publish_collection(self, name: str) -> None:
        self._require_client().publish(
            self.collection_state_topic, name, retain=True
        )

    def handle_message(self, topic: str, payload: str) -> None:
        if (
            topic == self.collection_command_topic
            and self.on_select is not None
        ):
            if payload in self.collections:
                self.on_select(payload)
            return

        if (
            topic == self.command_topic
            and self.on_command is not None
        ):
            try:
                data = json.loads(payload)
            except json.JSONDecodeError:
                self.publish_status("invalid command")
                return
            if not isinstance(data, dict):
                return

            action = data.get("action")
            args = data.get("args", [])
            player = data.get("player")
            if not isinstance(action, str):
                return
            if not isinstance(args, list) or not all(
                isinstance(item, str) for item in args
            ):
                return
            if player is not None and not isinstance(
                player, str
            ):
                player = None
            self.on_command(
                action, tuple(args), player
            )
