from __future__ import annotations

import pytest

from lyrionRemote.actions import InvalidActionArguments
from lyrionRemote.actions.sources import (
    resolve_source,
    resolve_sources,
)
from lyrionRemote.config import Settings


def settings(tmp_path) -> Settings:
    return Settings(
        general={
            "server": "127.0.0.1",
            "music_path": tmp_path,
            "server_music_path": "/music",
        }
    )


def test_urls_pass_through() -> None:
    cfg = Settings(general={"server": "127.0.0.1"})

    assert resolve_source(
        "http://example.test/a.mp3", cfg
    ) == ["http://example.test/a.mp3"]


def test_local_file_and_relative_path(tmp_path) -> None:
    song = tmp_path / "song one.mp3"
    song.write_bytes(b"audio")
    cfg = settings(tmp_path)

    assert resolve_source(str(song), cfg) == [
        "file:///music/song%20one.mp3"
    ]
    assert resolve_source("song one.mp3", cfg) == [
        "file:///music/song%20one.mp3"
    ]


def test_directory_expands_audio_files(tmp_path) -> None:
    (tmp_path / "b.flac").write_bytes(b"audio")
    (tmp_path / "a.mp3").write_bytes(b"audio")
    (tmp_path / "notes.txt").write_text("text")
    cfg = settings(tmp_path)

    assert resolve_sources([str(tmp_path)], cfg) == (
        "file:///music/a.mp3",
        "file:///music/b.flac",
    )


def test_missing_source_raises(tmp_path) -> None:
    cfg = settings(tmp_path)

    with pytest.raises(InvalidActionArguments):
        resolve_source(str(tmp_path / "missing.mp3"), cfg)
