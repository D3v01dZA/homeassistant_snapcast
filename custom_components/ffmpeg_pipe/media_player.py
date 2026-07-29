"""Media player that pipes decoded audio through ffmpeg to an output sink."""

from __future__ import annotations

import asyncio
import logging
import shlex
from typing import Any

from homeassistant.components import media_source
from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
    async_process_play_media_url,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import (
    CONF_CHANNELS,
    CONF_EXTRA_ARGS,
    CONF_FFMPEG_BIN,
    CONF_OUTPUT,
    CONF_OUTPUT_FORMAT,
    CONF_SAMPLE_RATE,
    DEFAULT_CHANNELS,
    DEFAULT_EXTRA_ARGS,
    DEFAULT_FFMPEG_BIN,
    DEFAULT_NAME,
    DEFAULT_OUTPUT,
    DEFAULT_OUTPUT_FORMAT,
    DEFAULT_SAMPLE_RATE,
    DEFAULT_VOLUME,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the media player from a config entry."""
    async_add_entities([FFmpegPipePlayer(entry)])


class FFmpegPipePlayer(MediaPlayerEntity, RestoreEntity):
    """A media player that streams media through ffmpeg into an output pipe."""

    _attr_has_entity_name = False
    _attr_media_content_type = MediaType.MUSIC
    _attr_supported_features = (
        MediaPlayerEntityFeature.PLAY_MEDIA
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.BROWSE_MEDIA
    )

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize the player."""
        self._entry = entry
        self._attr_unique_id = entry.entry_id
        self._attr_state = MediaPlayerState.IDLE
        self._attr_volume_level = DEFAULT_VOLUME
        self._attr_is_volume_muted = False
        self._proc: asyncio.subprocess.Process | None = None
        self._proc_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()
        self._current_media: str | None = None
        self._apply_config()

    def _apply_config(self) -> None:
        """Read the current name / ffmpeg settings from the config entry."""
        cfg = {**self._entry.data, **self._entry.options}
        self._attr_name = cfg.get(CONF_NAME, DEFAULT_NAME)
        self._ffmpeg_bin = cfg.get(CONF_FFMPEG_BIN, DEFAULT_FFMPEG_BIN)
        self._output = cfg.get(CONF_OUTPUT, DEFAULT_OUTPUT)
        self._sample_rate = int(cfg.get(CONF_SAMPLE_RATE, DEFAULT_SAMPLE_RATE))
        self._channels = int(cfg.get(CONF_CHANNELS, DEFAULT_CHANNELS))
        self._output_format = cfg.get(CONF_OUTPUT_FORMAT, DEFAULT_OUTPUT_FORMAT)
        self._extra_args = cfg.get(CONF_EXTRA_ARGS, DEFAULT_EXTRA_ARGS)

    async def async_added_to_hass(self) -> None:
        """Restore the last known volume / mute state when the entity loads."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is None:
            return
        volume = last_state.attributes.get("volume_level")
        if volume is not None:
            try:
                self._attr_volume_level = max(0.0, min(1.0, float(volume)))
            except (TypeError, ValueError):
                pass
        muted = last_state.attributes.get("is_volume_muted")
        if muted is not None:
            self._attr_is_volume_muted = bool(muted)

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info so the player shows up as its own device."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry.entry_id)},
            name=self._attr_name,
            manufacturer="FFmpeg Pipe",
            model="ffmpeg output pipe",
        )

    def _build_command(self) -> list[str]:
        """Assemble the ffmpeg command line for the current media/volume."""
        # Muting simply drives the volume filter multiplier to zero.
        volume = 0.0 if self._attr_is_volume_muted else (self._attr_volume_level or 0.0)

        args: list[str] = [
            self._ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-re",
            "-i",
            self._current_media or "",
            "-ar",
            str(self._sample_rate),
            "-ac",
            str(self._channels),
            "-filter:a",
            f"volume={volume:.4f}",
            "-f",
            self._output_format,
        ]
        if self._extra_args:
            args.extend(shlex.split(self._extra_args))
        # Overwrite the target if it already exists (safe for FIFOs/files).
        args.extend(["-y", self._output])
        return args

    async def _stop_process(self) -> None:
        """Terminate any running ffmpeg process."""
        task, self._proc_task = self._proc_task, None
        proc, self._proc = self._proc, None
        if proc is not None and proc.returncode is None:
            try:
                proc.terminate()
                await asyncio.wait_for(proc.wait(), timeout=5)
            except asyncio.TimeoutError:
                proc.kill()
            except ProcessLookupError:
                pass
        if task is not None:
            task.cancel()

    async def _start_process(self) -> None:
        """(Re)start ffmpeg for the current media at the current volume."""
        await self._stop_process()

        if not self._current_media:
            return

        command = self._build_command()
        _LOGGER.debug("Starting ffmpeg: %s", " ".join(shlex.quote(a) for a in command))
        try:
            self._proc = await asyncio.create_subprocess_exec(
                *command,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as err:
            _LOGGER.error("ffmpeg binary '%s' not found: %s", self._ffmpeg_bin, err)
            self._attr_state = MediaPlayerState.IDLE
            self.async_write_ha_state()
            return

        self._attr_state = MediaPlayerState.PLAYING
        self.async_write_ha_state()
        self._proc_task = self.hass.async_create_task(self._watch_process(self._proc))

    async def _watch_process(self, proc: asyncio.subprocess.Process) -> None:
        """Wait for the process to finish and update state / log errors."""
        try:
            _, stderr = await proc.communicate()
        except asyncio.CancelledError:
            return
        if proc.returncode not in (0, None) and stderr:
            _LOGGER.error(
                "ffmpeg exited with code %s: %s",
                proc.returncode,
                stderr.decode(errors="replace").strip(),
            )
        # Only fall back to idle if this is still the active process.
        if proc is self._proc:
            self._proc = None
            self._current_media = None
            self._attr_state = MediaPlayerState.IDLE
            self.async_write_ha_state()

    async def async_play_media(
        self, media_type: str, media_id: str, **kwargs: Any
    ) -> None:
        """Resolve and play a piece of media through ffmpeg."""
        if media_source.is_media_source_id(media_id):
            resolved = await media_source.async_resolve_media(
                self.hass, media_id, self.entity_id
            )
            media_id = resolved.url

        media_id = async_process_play_media_url(self.hass, media_id)

        async with self._lock:
            self._current_media = media_id
            await self._start_process()

    async def async_set_volume_level(self, volume: float) -> None:
        """Set the volume level, restarting the stream if one is playing."""
        self._attr_volume_level = max(0.0, min(1.0, volume))
        async with self._lock:
            if self._proc is not None:
                await self._start_process()
            else:
                self.async_write_ha_state()

    async def async_mute_volume(self, mute: bool) -> None:
        """Mute or unmute, restarting the stream if one is playing."""
        self._attr_is_volume_muted = mute
        async with self._lock:
            if self._proc is not None:
                await self._start_process()
            else:
                self.async_write_ha_state()

    async def async_media_play(self) -> None:
        """Resume playback of the last media (restarts from the beginning)."""
        async with self._lock:
            if self._current_media and self._proc is None:
                await self._start_process()

    async def async_media_stop(self) -> None:
        """Stop playback and tear down ffmpeg."""
        async with self._lock:
            self._current_media = None
            await self._stop_process()
            self._attr_state = MediaPlayerState.IDLE
            self.async_write_ha_state()

    async def async_browse_media(
        self,
        media_content_type: str | None = None,
        media_content_id: str | None = None,
    ) -> Any:
        """Let the user browse Home Assistant media sources."""
        return await media_source.async_browse_media(
            self.hass,
            media_content_id,
            content_filter=lambda item: item.media_content_type.startswith("audio/"),
        )

    async def async_will_remove_from_hass(self) -> None:
        """Ensure the ffmpeg process is stopped when the entity is removed."""
        await self._stop_process()
