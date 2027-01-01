from __future__ import annotations

from typing import Literal, Protocol

IndicatorState = Literal["idle", "busy", "error"]


class Display(Protocol):
    def show(self, text: str) -> None: ...

    def clear(self) -> None: ...

    def close(self) -> None: ...


class Indicator(Protocol):
    def set(self, state: IndicatorState) -> None: ...

    def close(self) -> None: ...


class ButtonInput(Protocol):
    def start(self) -> None: ...

    def close(self) -> None: ...


class RotaryEncoder(Protocol):
    def start(self) -> None: ...

    def close(self) -> None: ...
