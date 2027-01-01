from __future__ import annotations

from collections.abc import Iterable

from lyrionRemote.actions.errors import UnknownActionError
from lyrionRemote.actions.models import (
    Action,
    ActionContext,
    ActionRequest,
    ActionResult,
)


class ActionRegistry:
    def __init__(self) -> None:
        self._actions: dict[str, Action] = {}

    def register(self, action: Action) -> Action:
        for name in (action.name, *action.aliases):
            key = name.casefold()
            if key in self._actions:
                raise ValueError(f"Duplicate action name: {name}")
            self._actions[key] = action
        return action

    def get(self, name: str) -> Action:
        key = name.casefold()
        try:
            return self._actions[key]
        except KeyError as exc:
            raise UnknownActionError(name) from exc

    def actions(self) -> list[Action]:
        return list(dict.fromkeys(self._actions.values()))

    def names(self) -> tuple[str, ...]:
        return tuple(action.name for action in self.actions())

    def help_text(self) -> str:
        lines = []
        for action in self.actions():
            usage = f" {action.usage}" if action.usage else ""
            lines.append(
                f"{action.name}{usage}: {action.help}"
            )
        return "\n".join(lines)

    async def execute(
        self,
        name: str,
        context: ActionContext,
        args: Iterable[str] = (),
        player: str | None = None,
    ) -> ActionResult:
        action = self.get(name)
        request = ActionRequest(
            args=tuple(args),
            player=player,
        )
        return await action.handler(context, request)
