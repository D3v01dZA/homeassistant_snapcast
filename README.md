# FFmpeg Pipe Media Player

A Home Assistant custom integration that adds a **media player** entity backed by
[`ffmpeg`](https://ffmpeg.org/). When you play media to the entity, it launches
`ffmpeg` to decode the source and write raw audio to an **output pipe** — for
example a [Snapcast](https://github.com/badaix/snapcast) named pipe (FIFO), so
any media you send lands on your whole-home audio system.

It is fully configurable from the UI and installable through
[HACS](https://hacs.xyz/).

## Features

- Media player entity created and configured entirely from the UI (config flow).
- Plays anything Home Assistant can hand it: TTS, media-source items, URLs.
- **Volume** control (and mute) — implemented via ffmpeg's `volume` audio filter.
- Editable **name** and output pipeline via the entity's options.
- Sensible defaults matching a Snapcast pipe sink:

  ```
  ffmpeg -i <source> -ar 44100 -ac 2 -f s16le /tmp/snapcast/snaphomeassistant
  ```

## Requirements

- `ffmpeg` must be installed and on the `PATH` of the machine running Home
  Assistant (the Home Assistant OS / Container images already ship it).
- The output target should exist and be writable. For Snapcast, create the pipe
  and point a Snapserver stream at it, e.g.:

  ```ini
  # snapserver.conf
  source = pipe:///tmp/snapcast/snaphomeassistant?name=HomeAssistant&mode=create
  ```

## Installation (HACS)

1. In HACS, open the three-dot menu → **Custom repositories**.
2. Add `https://github.com/D3v01dZA/homeassistant_snapcast` with category
   **Integration**.
3. Install **FFmpeg Pipe Media Player** and restart Home Assistant.

### Manual installation

Copy `custom_components/ffmpeg_pipe` into your Home Assistant
`config/custom_components/` directory and restart.

## Configuration

**Settings → Devices & Services → Add Integration → FFmpeg Pipe Media Player.**

| Field | Default | Description |
| --- | --- | --- |
| Name | `FFmpeg Pipe` | Friendly name of the media player. |
| Output pipe / target path | `/tmp/snapcast/snaphomeassistant` | Where ffmpeg writes audio. |
| ffmpeg binary | `ffmpeg` | Path to the ffmpeg executable. |
| Sample rate (Hz) | `44100` | `-ar` value. |
| Channels | `2` | `-ac` value. |
| Output format | `s16le` | `-f` value. |
| Extra ffmpeg arguments | _(empty)_ | Appended before the output target. |

All of these — including the name — can be changed later via the integration's
**Configure** (options) button. The player reloads automatically after saving.

## Notes / limitations

- Because the source is streamed live to a pipe, **changing volume, muting, or
  pressing play restarts the current track from the beginning** (ffmpeg is
  relaunched with the new `volume` filter value). This is expected for a
  pipe/FIFO sink and works well for TTS and short clips.
- There is no true "pause" for a live pipe; **Stop** tears down the ffmpeg
  process.
