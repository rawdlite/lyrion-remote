from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from urllib.parse import quote

from lyrionRemote.actions.errors import InvalidActionArguments
from lyrionRemote.config import Settings

_URL_PREFIXES = (
    "http://",
    "https://",
    "file://",
)
_AUDIO_SUFFIXES = {".flac", ".mp3"}


def _server_uri(path: Path, settings: Settings) -> str:
    music_path = settings.general.music_path
    if music_path is not None:
        try:
            relative = path.resolve().relative_to(
                music_path.expanduser().resolve()
            )
        except ValueError:
            pass
        else:
            server_path = (
                settings.general.server_music_path.rstrip("/")
                + "/"
                + relative.as_posix()
            )
            if not server_path.startswith("/"):
                server_path = "/" + server_path
            return "file://" + quote(
                server_path, safe="/"
            )

    return path.resolve().as_uri()


def resolve_source(
    value: str, settings: Settings
) -> list[str]:
    if value.startswith(_URL_PREFIXES):
        return [value]

    path = Path(value).expanduser()
    if (
        not path.is_absolute()
        and settings.general.music_path is not None
    ):
        path = settings.general.music_path / path

    if path.is_dir():
        urls = [
            _server_uri(item, settings)
            for item in sorted(path.iterdir())
            if item.is_file()
            and item.suffix.casefold() in _AUDIO_SUFFIXES
        ]
        if not urls:
            raise InvalidActionArguments(
                f"No audio files found in {path}"
            )
        return urls

    if path.is_file():
        return [_server_uri(path, settings)]

    raise InvalidActionArguments(
        f"Source not found: {value}"
    )


def resolve_sources(
    values: Iterable[str], settings: Settings
) -> tuple[str, ...]:
    urls: list[str] = []
    for value in values:
        urls.extend(resolve_source(value, settings))
    return tuple(urls)
