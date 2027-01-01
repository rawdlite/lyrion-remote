from __future__ import annotations

from lyrionRemote.hardware.protocols import IndicatorState


class ConsoleDisplay:
    def show(self, text: str) -> None:
        print(text)

    def clear(self) -> None:
        self.show("")

    def close(self) -> None:
        pass


class NullIndicator:
    def set(self, state: IndicatorState) -> None:
        pass

    def close(self) -> None:
        pass


class NullButtonInput:
    def start(self) -> None:
        pass

    def close(self) -> None:
        pass


class NullRotaryEncoder:
    def start(self) -> None:
        pass

    def close(self) -> None:
        pass
