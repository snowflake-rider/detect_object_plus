"""Discover microphones and provide typed device information."""

from __future__ import annotations

from dataclasses import dataclass

import sounddevice as sd


@dataclass(frozen=True)
class AudioInputInfo:
    """Information needed to identify and open one audio input device."""

    index: int
    name: str
    channels: int
    samplerate: float


class AudioInput:
    """Store the audio input selected for one application run."""

    def __init__(self, info: AudioInputInfo) -> None:
        """Save the selected audio input information for this program run."""
        self.info = info

    @staticmethod
    def list_devices() -> list[AudioInputInfo]:
        """Return every device that can record audio."""
        inputs: list[AudioInputInfo] = []

        # query_devices() includes both input devices (microphones) and output
        # devices (speakers). enumerate() preserves sounddevice's device index.
        for index, device in enumerate(sd.query_devices()):
            input_channels = int(device["max_input_channels"])

            # A device with zero input channels cannot record audio.
            if input_channels == 0:
                continue

            inputs.append(_input_info(index, device))

        return inputs


def _input_info(index: int, device: dict) -> AudioInputInfo:
    return AudioInputInfo(
        index,
        str(device["name"]),
        int(device["max_input_channels"]),
        float(device["default_samplerate"]),
    )


def input_device_info(index: int) -> AudioInputInfo:
    """Query current device capabilities before opening a microphone."""
    try:
        return _input_info(index, dict(sd.query_devices(device=index, kind="input")))
    except (sd.PortAudioError, ValueError) as error:
        raise ValueError(f"Input device {index} is unavailable: {error}") from error


def default_input_device_id() -> int:
    """Resolve the current system microphone, rejecting the no-device sentinel."""
    index = sd.default.device[0]
    if index is None or int(index) < 0:
        raise RuntimeError("No default input device is available.")
    return int(index)
