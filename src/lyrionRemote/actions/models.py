from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from lyrionRemote.config import Settings
    from lyrionRemote.core import LyrionClient


@dataclass(frozen=True, slots=True)
class ActionContext:
    client: LyrionClient
    settings: Settings


@dataclass(frozen=True, slots=True)
class ActionRequest:
    args: tuple[str, ...] = ()
    player: str | None = None


@dataclass(frozen=True, slots=True)
class ActionResult:
    message: str | None = None
    data: Any = None


ActionHandler = Callable[
    [ActionContext, ActionRequest],
    Awaitable[ActionResult],
]


@dataclass(frozen=True, slots=True)
class Action:
    name: str
    help: str
    handler: ActionHandler
    aliases: tuple[str, ...] = ()
    usage: str = ""
    player_argument: bool = True
