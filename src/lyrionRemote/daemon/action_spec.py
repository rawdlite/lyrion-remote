from __future__ import annotations

import shlex

from lyrionRemote.actions import ActionError

_PREFIXES = (
    ("uv", "run", "lmscommander"),
    ("uv", "run", "lyrion-remote"),
    ("lmscommander",),
    ("lyrion-remote",),
)


def parse_action_spec(value: str) -> tuple[str, tuple[str, ...]]:
    parts = shlex.split(value)
    if not parts:
        raise ActionError("Empty button action")

    for prefix in _PREFIXES:
        if tuple(parts[: len(prefix)]) == prefix:
            parts = parts[len(prefix) :]
            break

    if not parts:
        raise ActionError(
            "Button action does not contain an action name"
        )

    return parts[0], tuple(parts[1:])
