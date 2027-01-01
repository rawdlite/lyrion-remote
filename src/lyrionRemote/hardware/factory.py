from __future__ import annotations

import logging
from collections.abc import Callable

from lyrionRemote.config import Settings
from lyrionRemote.hardware.console import (
    ConsoleDisplay,
    NullButtonInput,
    NullIndicator,
    NullRotaryEncoder,
)
from lyrionRemote.hardware.errors import HardwareUnavailableError
from lyrionRemote.hardware.gpio import (
    GpioButtonInput,
    GpioLedIndicator,
    GpioRotaryEncoder,
    LcdDisplay,
    OledDisplay,
)
from lyrionRemote.hardware.protocols import (
    ButtonInput,
    Display,
    Indicator,
    RotaryEncoder,
)

logger = logging.getLogger(__name__)


def create_display(settings: Settings) -> Display:
    display_type = settings.display.type.casefold()
    try:
        if display_type == "lcd":
            return LcdDisplay()
        if display_type == "oled":
            return OledDisplay()
    except HardwareUnavailableError as exc:
        logger.warning(
            "Falling back to console display: %s", exc
        )
    return ConsoleDisplay()


def create_indicator(settings: Settings) -> Indicator:
    led = settings.led
    if led.led_green is None and led.led_red is None:
        return NullIndicator()
    try:
        return GpioLedIndicator(
            led.led_green,
            led.led_red,
            led.led_yellow,
        )
    except HardwareUnavailableError as exc:
        logger.warning(
            "Falling back to no indicator LEDs: %s", exc
        )
        return NullIndicator()


def create_button_input(
    settings: Settings,
    callback: Callable[[str], None],
) -> ButtonInput:
    pins = dict(settings.button_config)

    chooser = settings.chooser
    if (
        chooser.type.casefold() == "button"
        and chooser.button is not None
    ):
        if chooser.button.button_fwd is not None:
            pins["chooser_next"] = chooser.button.button_fwd
        if chooser.button.button_bwd is not None:
            pins["chooser_previous"] = (
                chooser.button.button_bwd
            )
        if chooser.button.button_sel is not None:
            pins["chooser_select"] = (
                chooser.button.button_sel
            )

    if not pins:
        return NullButtonInput()

    try:
        return GpioButtonInput(pins, callback)
    except HardwareUnavailableError as exc:
        logger.warning(
            "Falling back to no buttons: %s", exc
        )
        return NullButtonInput()


def create_rotary_encoder(
    settings: Settings,
    on_rotate: Callable[[int], None],
    on_select: Callable[[], None],
) -> RotaryEncoder:
    rotary = (
        settings.chooser.rotary
        if settings.chooser.rotary is not None
        else settings.rotary
    )
    if rotary is None:
        return NullRotaryEncoder()

    enabled = (
        rotary.enabled
        or settings.chooser.type.casefold() == "rotary"
    )
    if not enabled:
        return NullRotaryEncoder()

    if (
        rotary.clk_pin is None
        or rotary.dt_pin is None
    ):
        logger.warning(
            "Rotary encoder pins are not configured"
        )
        return NullRotaryEncoder()

    try:
        return GpioRotaryEncoder(
            rotary.clk_pin,
            rotary.dt_pin,
            rotary.sw_pin,
            on_rotate,
            on_select,
        )
    except HardwareUnavailableError as exc:
        logger.warning(
            "Falling back to no rotary encoder: %s", exc
        )
        return NullRotaryEncoder()
