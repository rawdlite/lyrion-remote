from pathlib import Path

import pytest

from lyrionRemote.config import (
    ConfigInvalidError,
    ConfigNotFoundError,
    load_config,
    load_settings,
)


def write_configs(tmp_path, config_text, urls_text=""):
    config_path = tmp_path / "config.toml"
    urls_path = tmp_path / "urls.conf"
    config_path.write_text(config_text, encoding="utf-8")
    urls_path.write_text(urls_text, encoding="utf-8")
    return config_path, urls_path


def test_load_settings_from_explicit_path(tmp_path):
    config_path, urls_path = write_configs(
        tmp_path,
        """
        [general]
        server = "192.0.2.10"
        port = 9001
        player = "Kitchen"
        debug = "true"
        log_dir = "/tmp"

        [rotary]
        enabled = false
        clk_pin = 21
        dt_pin = 20
        sw_pin = 16

        [button_config]
        ob1 = 24

        [button_actions]
        ob1 = "pause"

        [led]
        led_green = 12
        led_red = 13

        [display]
        type = "lcd"

        [chooser]
        type = "button"

        [chooser.button]
        button_fwd = 21
        button_bwd = 26
        button_sel = 19
        """,
    )

    settings = load_settings(config_path, urls_path)

    assert settings.general.server == "192.0.2.10"
    assert settings.general.port == 9001
    assert settings.general.player == "Kitchen"
    assert settings.general.debug is True
    assert settings.rotary is not None
    assert settings.rotary.clk_pin == 21
    assert settings.button_config == {"ob1": 24}
    assert settings.button_actions == {"ob1": "pause"}
    assert settings.led.led_green == 12
    assert settings.display.type == "lcd"
    assert settings.chooser.button is not None
    assert settings.chooser.button.button_sel == 19


def test_urls_are_merged_and_case_insensitive(tmp_path):
    config_path, urls_path = write_configs(
        tmp_path,
        """
        [general]
        server = "127.0.0.1"

        [urls]
        Radio1 = "http://example.test/radio"

        [[url_entries]]
        name = "Jazz"
        value = ["playlist", "play", "Jazz"]
        """,
        """
        [urls]
        Krautrock = ["http://example.test/a", "http://example.test/b"]
        """,
    )

    settings = load_settings(config_path, urls_path)
    collections = settings.collections()

    assert collections["Radio1"] == "http://example.test/radio"
    assert collections["Krautrock"] == [
        "http://example.test/a",
        "http://example.test/b",
    ]
    assert collections["Jazz"] == ["playlist", "play", "Jazz"]


def test_collections_are_idempotent():
    from lyrionRemote.config import Settings

    settings = Settings(
        general={"server": "127.0.0.1"},
        urls={"Radio": ["http://a", "http://b"]},
        url_entries=[
            {"name": "Radio", "value": "http://c"}
        ],
    )

    assert settings.collections() == {
        "Radio": ["http://a", "http://b", "http://c"]
    }
    assert settings.collections() == {
        "Radio": ["http://a", "http://b", "http://c"]
    }


def test_missing_config_raises(tmp_path):
    with pytest.raises(ConfigNotFoundError):
        load_settings(tmp_path / "missing.toml")


def test_invalid_config_raises(tmp_path):
    config_path, urls_path = write_configs(
        tmp_path,
        '[general]\nport = 9000\n',
    )

    with pytest.raises(ConfigInvalidError):
        load_settings(config_path, urls_path)


def test_sample_config_loads(tmp_path):
    root = Path(__file__).resolve().parents[1]
    urls_path = tmp_path / "urls.conf"
    urls_path.write_text("", encoding="utf-8")

    settings = load_settings(
        root / "config-sample.toml", urls_path
    )

    assert settings.general.server == "192.168.2.10"
    assert settings.general.music_path == Path(
        "/data/music/music_data"
    )
    assert settings.mqtt.enabled is False


def test_load_config_exits_on_error(monkeypatch, tmp_path):
    missing = tmp_path / "missing.toml"
    monkeypatch.setenv("LYRION_REMOTE_CONFIG", str(missing))

    with pytest.raises(SystemExit) as exc_info:
        load_config()

    assert exc_info.value.code == 1
