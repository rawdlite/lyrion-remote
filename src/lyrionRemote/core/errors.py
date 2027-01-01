from __future__ import annotations


class LyrionError(Exception):
    pass


class LyrionConnectionError(LyrionError):
    pass


class LyrionCommandError(LyrionError):
    def __init__(self, message: str, command: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.command = command


class PlayerNotFoundError(LyrionError):
    pass


class AmbiguousPlayerError(LyrionError):
    pass
