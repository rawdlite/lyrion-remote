from __future__ import annotations

import json

from lyrionRemote.config import MqttConfig
from lyrionRemote.ha import MqttBridge


class FakeMqtt:
    def __init__(self) -> None:
        self.on_connect = None
        self.on_message = None
        self.connected = False
        self.published: list[tuple[str, str, bool]] = []
        self.subscribed: list[str] = []

    def connect(self) -> None:
        self.connected = True

    def disconnect(self) -> None:
        self.connected = False

    def publish(
        self, topic: str, payload: str, retain: bool = False
    ) -> None:
        self.published.append((topic, payload, retain))

    def subscribe(self, topic: str) -> None:
        self.subscribed.append(topic)


def make_bridge(selects, commands):
    settings = MqttConfig(
        enabled=True,
        instance="test",
        device_name="Test Remote",
    )
    bridge = MqttBridge(
        settings,
        button_names=["ob2", "ob1"],
        collections=["Radio", "Jazz"],
        on_select=selects.append,
        on_command=lambda action, args, player: commands.append(
            (action, args, player)
        ),
    )
    mqtt = FakeMqtt()
    bridge.attach_client(mqtt)
    return bridge, mqtt


def test_on_connected_publishes_discovery() -> None:
    bridge, mqtt = make_bridge([], [])

    bridge.on_connected()

    assert mqtt.subscribed == [
        "lyrion-remote/collection/set",
        "lyrion-remote/command",
    ]
    assert (
        "lyrion-remote/availability",
        "online",
        True,
    ) in mqtt.published
    assert (
        "lyrion-remote/status/state",
        "ready",
        True,
    ) in mqtt.published

    discovery = {
        topic: json.loads(payload)
        for topic, payload, retain in mqtt.published
        if topic.startswith("homeassistant/")
        and retain
    }
    event = discovery[
        "homeassistant/event/lyrion_remote_test/button/config"
    ]
    select = discovery[
        "homeassistant/select/lyrion_remote_test/collection/config"
    ]
    status = discovery[
        "homeassistant/sensor/lyrion_remote_test/status/config"
    ]

    assert event["event_types"] == ["ob1", "ob2"]
    assert select["options"] == ["Jazz", "Radio"]
    assert status["state_topic"] == "lyrion-remote/status/state"
    assert event["device"]["name"] == "Test Remote"


def test_handle_collection_and_command_messages() -> None:
    selects: list[str] = []
    commands: list[tuple[str, tuple[str, ...], str | None]] = []
    bridge, _ = make_bridge(selects, commands)

    bridge.handle_message(
        "lyrion-remote/collection/set", "Radio"
    )
    bridge.handle_message(
        "lyrion-remote/collection/set", "Unknown"
    )
    bridge.handle_message(
        "lyrion-remote/command",
        json.dumps(
            {
                "action": "volume",
                "args": ["30"],
                "player": "Kitchen",
            }
        ),
    )
    bridge.handle_message(
        "lyrion-remote/command", "not-json"
    )

    assert selects == ["Radio"]
    assert commands == [
        ("volume", ("30",), "Kitchen")
    ]


def test_publish_button_and_stop() -> None:
    bridge, mqtt = make_bridge([], [])

    bridge.publish_button("ob1")
    bridge.publish_collection("Jazz")
    bridge.stop()

    assert mqtt.published == [
        (
            "lyrion-remote/button/state",
            '{"event_type": "ob1"}',
            False,
        ),
        (
            "lyrion-remote/collection/state",
            "Jazz",
            True,
        ),
        (
            "lyrion-remote/availability",
            "offline",
            True,
        ),
    ]
    assert mqtt.connected is False
