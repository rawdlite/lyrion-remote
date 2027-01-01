from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from lyrionRemote.hardware.errors import HardwareUnavailableError
from lyrionRemote.hardware.protocols import IndicatorState


class GpioButtonInput:
    def __init__(
        self,
        pins: dict[str, int],
        callback: Callable[[str], None],
    ) -> None:
        try:
            from gpiozero import Button
        except ImportError as exc:
            raise HardwareUnavailableError(
                "gpiozero is not installed"
            ) from exc

        self._buttons: list[Any] = []
        for name, pin in pins.items():
            button = Button(
                pin,
                pull_up=False,
                hold_time=3,
                hold_repeat=False,
            )
            button.when_pressed = (
                lambda name=name: callback(name)
            )
            self._buttons.append(button)

    def start(self) -> None:
        pass

    def close(self) -> None:
        for button in self._buttons:
            button.close()
        self._buttons.clear()


class GpioRotaryEncoder:
    def __init__(
        self,
        clk_pin: int,
        dt_pin: int,
        sw_pin: int | None,
        on_rotate: Callable[[int], None],
        on_select: Callable[[], None],
    ) -> None:
        try:
            from pigpio_encoder.rotary import Rotary
        except ImportError as exc:
            raise HardwareUnavailableError(
                "pigpio-encoder is not installed"
            ) from exc

        self._rotary = Rotary(
            clk_gpio=clk_pin,
            dt_gpio=dt_pin,
            sw_gpio=sw_pin,
        )
        self._on_rotate = on_rotate
        self._on_select = on_select

    def start(self) -> None:
        self._rotary.setup_rotary(
            min=-1000000,
            max=1000000,
            scale=1,
            up_callback=self._up,
            down_callback=self._down,
        )
        self._rotary.setup_switch(
            debounce=200,
            long_press=False,
            sw_short_callback=self._select,
        )

    def _up(self, counter: int) -> None:
        self._on_rotate(1)

    def _down(self, counter: int) -> None:
        self._on_rotate(-1)

    def _select(self) -> None:
        self._on_select()

    def close(self) -> None:
        pass


class GpioLedIndicator:
    def __init__(
        self,
        green_pin: int | None,
        red_pin: int | None,
        yellow_pin: int | None = None,
        active_high: bool = True,
    ) -> None:
        try:
            from gpiozero import PWMLED
        except ImportError as exc:
            raise HardwareUnavailableError(
                "gpiozero is not installed"
            ) from exc

        self._green = (
            PWMLED(
                green_pin,
                active_high=active_high,
                initial_value=False,
            )
            if green_pin is not None
            else None
        )
        self._red = (
            PWMLED(
                red_pin,
                active_high=active_high,
                initial_value=False,
            )
            if red_pin is not None
            else None
        )
        self._yellow = (
            PWMLED(
                yellow_pin,
                active_high=active_high,
                initial_value=False,
            )
            if yellow_pin is not None
            else None
        )

    def set(self, state: IndicatorState) -> None:
        if self._green is not None:
            if state == "busy":
                self._green.on()
            else:
                self._green.off()
        if self._red is not None:
            if state == "error":
                self._red.on()
            else:
                self._red.off()
        if self._yellow is not None:
            if state == "idle":
                self._yellow.on()
            else:
                self._yellow.off()

    def close(self) -> None:
        for led in (
            self._green,
            self._red,
            self._yellow,
        ):
            if led is not None:
                led.close()


class LcdDisplay:
    def __init__(self) -> None:
        try:
            from lcd import LCD1602 as LCD
        except ImportError as exc:
            raise HardwareUnavailableError(
                "lcd is not installed"
            ) from exc

        LCD.init(0x27, 1)
        LCD.closelight()
        self._lcd = LCD

    def show(self, text: str) -> None:
        self._lcd.write(0, 1, text[:16])

    def clear(self) -> None:
        self.show("")

    def close(self) -> None:
        self._lcd.closelight()


class OledDisplay:
    def __init__(self) -> None:
        try:
            from luma.core.interface.serial import i2c
            from luma.core.render import canvas
            from luma.oled.device import sh1106
            from PIL import ImageFont
        except ImportError as exc:
            raise HardwareUnavailableError(
                "luma.oled is not installed"
            ) from exc

        self._canvas = canvas
        serial = i2c(port=1, address=0x3C)
        self._device = sh1106(serial)
        self._font = self._load_font(ImageFont)

    def _load_font(self, image_font: Any) -> Any:
        font_paths = [
            Path(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
            ),
            Path("/System/Library/Fonts/DejaVuSans.ttf"),
            Path.home() / ".fonts/DejaVuSans.ttf",
        ]
        for font_path in font_paths:
            try:
                return image_font.truetype(str(font_path), 20)
            except (FileNotFoundError, OSError):
                continue
        return image_font.load_default()

    def show(self, text: str) -> None:
        with self._canvas(self._device) as draw:
            draw.text(
                (5, 20),
                text,
                font=self._font,
                fill="white",
            )

    def clear(self) -> None:
        self.show("")

    def close(self) -> None:
        self._device.hide()
