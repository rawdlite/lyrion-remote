from __future__ import annotations


class ActionError(Exception):
    pass


class UnknownActionError(ActionError):
    def __init__(self, name: str) -> None:
        super().__init__(f"Unknown action: {name}")
        self.name = name


class InvalidActionArguments(ActionError):
    pass
