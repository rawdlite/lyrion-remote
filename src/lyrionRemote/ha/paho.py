from __future__ import annotations

from collections.abc import Callable
from typing import Any

from lyrionRemote.config import MqttConfig
from lyrionRemote.ha.errors import MqttUnavailableError


class PahoMqttClient:
    def __init__(self, settings: MqttConfig) -> None:
        self.settings = settings
        self.on_connect: Callable[[], None] | None = None
        self.on_message: (
            Callable[[str, str], None] | None
        ) = None
        self._client: Any = None

    def connect(self) -> None:
        if self._client is not None:
            return

        try:
            import paho.mqtt.client as mqtt
        except ImportError as exc:
            raise MqttUnavailableError(
                "paho-mqtt is not installed; install the mqtt extra"
            ) from exc

        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=(
                f"lyrion-remote-{self.settings.instance}"
            ),
        )
        if (
            self.settings.username is not None
            and self.settings.password is not None
        ):
            client.username_pw_set(
                self.settings.username,
                self.settings.password,
            )
        client.will_set(
            f"{self.settings.topic_prefix}/availability",
            "offline",
            retain=True,
        )
        client.on_connect = self._handle_connect
        client.on_message = self._handle_message
        client.connect(
            self.settings.host, self.settings.port
        )
        client.loop_start()
        self._client = client

    def _handle_connect(
        self,
        client: Any,
        userdata: Any,
        flags: Any,
        reason_code: Any,
        properties: Any = None,
    ) -> None:
        if getattr(reason_code, "is_failure", False):
            return
        if self.on_connect is not None:
            self.on_connect()

    def _handle_message(
        self, client: Any, userdata: Any, message: Any
    ) -> None:
        if self.on_message is not None:
            self.on_message(
                message.topic,
                message.payload.decode(
                    "utf-8", errors="replace"
                ),
            )

    def disconnect(self) -> None:
        if self._client is None:
            return
        self._client.loop_stop()
        self._client.disconnect()
        self._client = None

    def publish(
        self, topic: str, payload: str, retain: bool = False
    ) -> None:
        if self._client is None:
            return
        self._client.publish(
            topic, payload, retain=retain
        )

    def subscribe(self, topic: str) -> None:
        if self._client is None:
            return
        self._client.subscribe(topic)
