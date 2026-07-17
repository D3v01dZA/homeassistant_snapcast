"""Constants for the FFmpeg Pipe integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "ffmpeg_pipe"

# Config / options keys
CONF_FFMPEG_BIN: Final = "ffmpeg_bin"
CONF_OUTPUT: Final = "output"
CONF_SAMPLE_RATE: Final = "sample_rate"
CONF_CHANNELS: Final = "channels"
CONF_OUTPUT_FORMAT: Final = "output_format"
CONF_EXTRA_ARGS: Final = "extra_args"

# Defaults, matching a typical Snapcast named-pipe sink:
#   ffmpeg -i <source> -ar 44100 -ac 2 -f s16le /tmp/snapcast/snaphomeassistant
DEFAULT_NAME: Final = "FFmpeg Pipe"
DEFAULT_FFMPEG_BIN: Final = "ffmpeg"
DEFAULT_OUTPUT: Final = "/tmp/snapcast/snaphomeassistant"
DEFAULT_SAMPLE_RATE: Final = 44100
DEFAULT_CHANNELS: Final = 2
DEFAULT_OUTPUT_FORMAT: Final = "s16le"
DEFAULT_EXTRA_ARGS: Final = ""

DEFAULT_VOLUME: Final = 1.0
