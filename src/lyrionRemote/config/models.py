from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

UrlValue = str | list[Any]


class GeneralConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    server: str
    port: int = 9000
    player: str | None = None
    username: str | None = None
    password: str | None = None
    https: bool = False
    debug: bool = False
    log_dir: Path | None = None
    timeout: float = 10.0
    music_path: Path | None = None
    server_music_path: str = "/music"


class RotaryConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    enabled: bool = False
    timeout: int = 120
    clk_pin: int | None = None
    dt_pin: int | None = None
    sw_pin: int | None = None


class ChooserButtonConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    button_fwd: int | None = None
    button_bwd: int | None = None
    button_sel: int | None = None


class ChooserConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str = "button"
    rotary: RotaryConfig | None = None
    button: ChooserButtonConfig | None = None


class DisplayConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str = "none"


class LedConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    led_green: int | None = None
    led_red: int | None = None
    led_yellow: int | None = None


class MqttConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    enabled: bool = False
    host: str = "localhost"
    port: int = 1883
    username: str | None = None
    password: str | None = None
    topic_prefix: str = "lyrion-remote"
    discovery_prefix: str = "homeassistant"
    instance: str = "default"
    device_name: str = "Lyrion Remote"


class UrlEntry(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    value: UrlValue


def _copy_value(value: UrlValue) -> UrlValue:
    if isinstance(value, list):
        return list(value)
    return value


def append_collection(
    target: dict[str, UrlValue], name: str, value: UrlValue
) -> None:
    if name not in target:
        target[name] = _copy_value(value)
        return

    existing = target[name]
    if isinstance(existing, list):
        existing.append(_copy_value(value))
        return

    target[name] = [existing, _copy_value(value)]


class Settings(BaseModel):
    model_config = ConfigDict(extra="allow")

    general: GeneralConfig
    rotary: RotaryConfig | None = None
    button_config: dict[str, int] = Field(default_factory=dict)
    button_actions: dict[str, str] = Field(default_factory=dict)
    switch: dict[str, int] = Field(default_factory=dict)
    led: LedConfig = Field(default_factory=LedConfig)
    display: DisplayConfig = Field(default_factory=DisplayConfig)
    chooser: ChooserConfig = Field(default_factory=ChooserConfig)
    mqtt: MqttConfig = Field(default_factory=MqttConfig)
    urls: dict[str, UrlValue] = Field(default_factory=dict)
    url_entries: list[UrlEntry] = Field(default_factory=list)

    def collections(self) -> dict[str, UrlValue]:
        result = {
            name: _copy_value(value)
            for name, value in self.urls.items()
        }
        for entry in self.url_entries:
            append_collection(
                result, entry.name, entry.value
            )
        return result
