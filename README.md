# lyrion-remote

Control Logitech Media Server / Lyrion players from the command line, GPIO
buttons and rotary encoders, or Home Assistant.

The project is built around a typed async core, a shared action registry, and
optional hardware and MQTT adapters.

## Install

```bash
uv sync
```

Optional extras:

```bash
uv sync --extra hardware
uv sync --extra mqtt
```

## Configuration

Configuration is loaded from, in order:

1. `LYRION_REMOTE_CONFIG`
2. `/config/lyrion-remote/config.toml`
3. `~/.config/lyrion-remote/config.toml`

URL collections can be stored in the same file or in a sibling `urls.conf`.
`LYRION_REMOTE_URLS_CONFIG` overrides the URL file path.

See `config-sample.toml` and `urls.conf.sample` for examples.

## CLI

```bash
uv run lyrion-remote --help
uv run lyrion-remote status
uv run lyrion-remote now
uv run lyrion-remote play
uv run lyrion-remote play /path/to/album
uv run lyrion-remote play_choice Radio
uv run lyrion-remote show "Hello" "World"
uv run lyrion-remote volume 30
uv run lyrion-remote volume_up
```

`lmscommander` remains available as a compatibility alias.

Local files and directories are converted to LMS `file://` URLs. Set
`general.music_path` and `general.server_music_path` when the host and LMS see
the music library at different paths.

## GPIO daemon

```bash
uv sync --extra hardware
uv run gpiocontroller
```

Button actions in `[button_actions]` can reference CLI actions directly or use
the legacy command form:

```toml
[button_actions]
ob1 = "pause"
ob2 = "uv run lmscommander next"
lb1 = "lyrion-remote toggle_shuffle"
```

Arbitrary shell commands are no longer executed by the daemon. Use one of the
registered actions, or wrap custom behavior in a separate service.

The chooser uses the collections from `[urls]`, `urls.conf` and
`[[url_entries]]`.

## Home Assistant

The optional MQTT bridge publishes Home Assistant discovery entities for:

- an event entity for configured GPIO buttons
- a select entity for URL collections
- a status sensor for the daemon

Enable it in `config.toml`:

```toml
[mqtt]
enabled = true
host = "localhost"
port = 1883
topic_prefix = "lyrion-remote"
discovery_prefix = "homeassistant"
instance = "default"
device_name = "Lyrion Remote"
```

The bridge also accepts a generic JSON command topic:

```text
lyrion-remote/command
```

```json
{"action": "volume", "args": ["30"], "player": "Kitchen"}
```

Playback controls remain available through Home Assistant's native Squeezebox
`media_player` integration. The MQTT bridge only exposes remote-specific
features.

## Tests

```bash
uv run pytest
```
