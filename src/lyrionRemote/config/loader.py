from __future__ import annotations

import os
import sys
import tomllib
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from lyrionRemote.config.models import (
    Settings,
    UrlValue,
    append_collection,
)

PRODUCTION_CONFIG = Path("/config/lyrion-remote/config.toml")


class ConfigError(Exception):
    pass


class ConfigNotFoundError(ConfigError):
    pass


class ConfigInvalidError(ConfigError):
    pass


def find_config_path(path: Path | None = None) -> Path:
    if path is not None:
        candidate = Path(path).expanduser()
        if not candidate.is_file():
            raise ConfigNotFoundError(
                f"Configuration file not found: {candidate}"
            )
        return candidate

    env_path = os.getenv("LYRION_REMOTE_CONFIG")
    if env_path:
        candidate = Path(env_path).expanduser()
        if not candidate.is_file():
            raise ConfigNotFoundError(
                f"Configuration file not found: {candidate}"
            )
        return candidate

    if PRODUCTION_CONFIG.is_file():
        return PRODUCTION_CONFIG

    user_config = Path.home() / ".config" / "lyrion-remote" / "config.toml"
    if user_config.is_file():
        return user_config

    raise ConfigNotFoundError(
        "Configuration file not found. Set LYRION_REMOTE_CONFIG "
        f"or create {user_config}"
    )


def find_urls_path(
    config_path: Path, path: Path | None = None
) -> Path | None:
    if path is not None:
        candidate = Path(path).expanduser()
        if not candidate.is_file():
            raise ConfigNotFoundError(
                f"URL configuration file not found: {candidate}"
            )
        return candidate

    env_path = os.getenv("LYRION_REMOTE_URLS_CONFIG")
    if env_path:
        candidate = Path(env_path).expanduser()
        if not candidate.is_file():
            raise ConfigNotFoundError(
                f"URL configuration file not found: {candidate}"
            )
        return candidate

    sibling = config_path.parent / "urls.conf"
    if sibling.is_file():
        return sibling

    user_urls = Path.home() / ".config" / "lyrion-remote" / "urls.conf"
    if user_urls.is_file():
        return user_urls

    return None


def read_toml(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as fp:
            return tomllib.load(fp)
    except OSError as exc:
        raise ConfigError(
            f"Unable to read configuration file {path}: {exc}"
        ) from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigInvalidError(
            f"Unable to parse configuration file {path}: {exc}"
        ) from exc


def merge_url_data(
    data: dict[str, Any], extra: dict[str, Any]
) -> None:
    extra_urls = extra.get("urls")
    if isinstance(extra_urls, dict):
        target_urls = data.setdefault("urls", {})
        if isinstance(target_urls, dict):
            for name, value in extra_urls.items():
                if isinstance(name, str):
                    append_collection(
                        target_urls, name, value
                    )

    extra_entries = extra.get("url_entries")
    if isinstance(extra_entries, list):
        target_entries = data.setdefault("url_entries", [])
        if isinstance(target_entries, list):
            target_entries.extend(extra_entries)


def load_settings(
    path: Path | None = None,
    urls_path: Path | None = None,
) -> Settings:
    config_path = find_config_path(path)
    data = read_toml(config_path)

    resolved_urls_path = find_urls_path(config_path, urls_path)
    if resolved_urls_path is not None:
        merge_url_data(data, read_toml(resolved_urls_path))

    try:
        return Settings.model_validate(data)
    except ValidationError as exc:
        raise ConfigInvalidError(
            f"Invalid configuration in {config_path}: {exc}"
        ) from exc


def load_config(path: Path | None = None) -> dict[str, Any]:
    try:
        return load_settings(path).model_dump(mode="python")
    except ConfigError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


def collection_value(
    settings: Settings, name: str
) -> UrlValue:
    collections = settings.collections()
    if name in collections:
        return collections[name]
    folded = name.casefold()
    for key, value in collections.items():
        if key.casefold() == folded:
            return value
    raise KeyError(f'URL collection "{name}" not found')
