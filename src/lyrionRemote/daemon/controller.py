from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from contextlib import suppress

from lyrionRemote.actions import (
    ActionContext,
    ActionError,
    ActionRegistry,
)
from lyrionRemote.config import Settings
from lyrionRemote.core import LyrionClient
from lyrionRemote.daemon.action_spec import parse_action_spec
from lyrionRemote.daemon.events import (
    ButtonEvent,
    DaemonEvent,
    RotaryEvent,
    SelectEvent,
)
from lyrionRemote.hardware import (
    ButtonInput,
    Display,
    Indicator,
    NullButtonInput,
    NullRotaryEncoder,
    RotaryEncoder,
)

logger = logging.getLogger(__name__)


class RemoteDaemon:
    def __init__(
        self,
        client: LyrionClient,
        settings: Settings,
        registry: ActionRegistry,
        display: Display,
        indicator: Indicator,
        buttons: ButtonInput | None = None,
        rotary: RotaryEncoder | None = None,
    ) -> None:
        self.client = client
        self.settings = settings
        self.registry = registry
        self.display = display
        self.indicator = indicator
        self.buttons = buttons or NullButtonInput()
        self.rotary = rotary or NullRotaryEncoder()
        self.context = ActionContext(
            client=client, settings=settings
        )
        self._choices = sorted(
            settings.collections().keys()
        )
        self._choice_index = 0
        self.on_choice_changed: (
            Callable[[str], None] | None
        ) = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._events: asyncio.Queue[DaemonEvent] = (
            asyncio.Queue()
        )
        self._stop_event = asyncio.Event()

    def _schedule(self, event: DaemonEvent) -> None:
        if self._loop is None:
            return
        self._loop.call_soon_threadsafe(
            self._events.put_nowait, event
        )

    def on_button(self, name: str) -> None:
        self._schedule(ButtonEvent(name))

    def on_rotate(self, delta: int) -> None:
        self._schedule(RotaryEvent(delta))

    def on_select(self) -> None:
        self._schedule(SelectEvent())

    def stop(self) -> None:
        self._stop_event.set()

    async def run(self) -> None:
        self._loop = asyncio.get_running_loop()
        worker: asyncio.Task[None] | None = None

        try:
            self.buttons.start()
            self.rotary.start()
            self.display.show("Ready")
            self.indicator.set("idle")
            worker = asyncio.create_task(self._worker())
            await self._stop_event.wait()
        finally:
            if worker is not None:
                worker.cancel()
                with suppress(asyncio.CancelledError):
                    await worker
            self.buttons.close()
            self.rotary.close()
            self.display.clear()
            self.display.close()
            self.indicator.close()
            self._loop = None

    async def _worker(self) -> None:
        while True:
            event = await self._events.get()
            try:
                await self.handle_event(event)
            except Exception as exc:
                logger.exception(
                    "Hardware event failed: %s", exc
                )
                self.indicator.set("error")
                self.display.show(str(exc)[:32])
                await asyncio.sleep(1)
                self.indicator.set("idle")

    async def handle_event(self, event: DaemonEvent) -> None:
        if isinstance(event, ButtonEvent):
            if event.name == "chooser_next":
                self._move_choice(1)
            elif event.name == "chooser_previous":
                self._move_choice(-1)
            elif event.name == "chooser_select":
                await self._select_choice()
            else:
                await self._run_button_action(event.name)
        elif isinstance(event, RotaryEvent):
            self._move_choice(event.delta)
        elif isinstance(event, SelectEvent):
            await self._select_choice()

    def _move_choice(self, delta: int) -> None:
        if not self._choices or delta == 0:
            return
        self._choice_index = (
            self._choice_index + delta
        ) % len(self._choices)
        name = self._choices[self._choice_index]
        self.display.show(name[:32])
        if self.on_choice_changed is not None:
            self.on_choice_changed(name)

    async def _select_choice(self) -> None:
        if not self._choices:
            return
        name = self._choices[self._choice_index]
        if self.on_choice_changed is not None:
            self.on_choice_changed(name)
        await self.execute_action(
            "play_choice",
            (name,),
            display_text=name,
        )

    async def _run_button_action(self, name: str) -> None:
        spec = self.settings.button_actions.get(name)
        if spec is None:
            logger.warning(
                "No action configured for button %s", name
            )
            return

        try:
            action, args = parse_action_spec(spec)
        except ActionError as exc:
            self.indicator.set("error")
            self.display.show(str(exc)[:32])
            return

        await self._execute(action, args)

    async def execute_action(
        self,
        action: str,
        args: tuple[str, ...] = (),
        player: str | None = None,
        display_text: str | None = None,
    ) -> None:
        self.indicator.set("busy")
        self.display.show(
            (display_text or action)[:32]
        )
        try:
            result = await self.registry.execute(
                action, self.context, args, player
            )
            if result.message:
                line = result.message.splitlines()[0]
                self.display.show(line[:32])
        finally:
            self.indicator.set("idle")

    async def _execute(
        self, action: str, args: tuple[str, ...]
    ) -> None:
        await self.execute_action(action, args)
