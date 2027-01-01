from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ButtonEvent:
    name: str


@dataclass(frozen=True, slots=True)
class RotaryEvent:
    delta: int


@dataclass(frozen=True, slots=True)
class SelectEvent:
    pass


DaemonEvent = ButtonEvent | RotaryEvent | SelectEvent
