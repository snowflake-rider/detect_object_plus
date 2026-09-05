"""Tests for device discovery and current microphone capabilities."""

from __future__ import annotations

import unittest
from unittest.mock import patch

import cv2
from cv2_enumerate_cameras.camera_info import CameraInfo

from odia.devices.audio import (
    AudioInput,
    AudioInputInfo,
)
from odia.devices.camera import Camera


class CameraDiscoveryTests(unittest.TestCase):
    """Verify camera enumeration through the platform backend."""

    def test_lists_cameras_from_preferred_backend(self) -> None:
        camera_info = CameraInfo(
            2,
            "Test Camera",
            "/dev/test-camera",
            None,
            None,
            cv2.CAP_AVFOUNDATION,
        )

        with (
            patch(
                "odia.devices.camera.platform.system",
                return_value="Darwin",
            ),
            patch(
                "odia.devices.camera.supported_backends",
                [cv2.CAP_AVFOUNDATION],
            ),
            patch(
                "odia.devices.camera.enumerate_cameras",
                return_value=[camera_info],
            ) as enumerate_devices,
        ):
            cameras = Camera.list_devices()

        self.assertEqual(cameras, [camera_info])
        enumerate_devices.assert_called_once_with(cv2.CAP_AVFOUNDATION)


class AudioDiscoveryTests(unittest.TestCase):
    """Verify that audio devices are separated by their channel direction."""

    def setUp(self) -> None:
        self.devices = [
            {
                "name": "Microphone",
                "max_input_channels": 1,
                "max_output_channels": 0,
                "default_samplerate": 16000.0,
            },
            {
                "name": "Speakers",
                "max_input_channels": 0,
                "max_output_channels": 2,
                "default_samplerate": 48000.0,
            },
            {
                "name": "Headset",
                "max_input_channels": 1,
                "max_output_channels": 2,
                "default_samplerate": 44100.0,
            },
        ]

    def test_lists_only_devices_with_input_channels(self) -> None:
        with patch(
            "odia.devices.audio.sd.query_devices",
            return_value=self.devices,
        ):
            inputs = AudioInput.list_devices()

        self.assertEqual(
            inputs,
            [
                AudioInputInfo(0, "Microphone", 1, 16000.0),
                AudioInputInfo(2, "Headset", 1, 44100.0),
            ],
        )


class MicrophoneOpeningTests(unittest.TestCase):
    def test_opening_uses_current_device_capabilities_and_requested_format(self):
        from odia.speech.whisper import WhisperAudioManager

        device = {
            "name": "USB Mic",
            "max_input_channels": 1,
            "default_samplerate": 48000.0,
        }
        with (
            patch("odia.devices.audio.sd.query_devices", return_value=device) as query,
            patch("odia.speech.whisper.sd.check_input_settings") as check,
            patch("odia.speech.whisper.sd.InputStream") as stream,
        ):
            manager = WhisperAudioManager(device_id=7, sample_rate=16000)
            manager.create_stream()
            query.assert_called_once_with(device=7, kind="input")
            check.assert_called_once_with(
                device=7, samplerate=16000, channels=1, dtype="float32"
            )
            self.assertEqual(stream.call_args.kwargs["device"], 7)
            manager.close()

    def test_missing_default_microphone_reports_actionable_failure(self):
        from types import SimpleNamespace

        from odia.devices.audio import default_input_device_id

        with patch("odia.devices.audio.sd.default", SimpleNamespace(device=(-1, -1))):
            with self.assertRaisesRegex(RuntimeError, "No default input device"):
                default_input_device_id()

    def test_insufficient_channels_do_not_open_stream(self):
        from odia.speech.whisper import WhisperAudioManager

        device = {
            "name": "Mono Mic",
            "max_input_channels": 1,
            "default_samplerate": 48000.0,
        }
        with (
            patch("odia.devices.audio.sd.query_devices", return_value=device),
            patch("odia.speech.whisper.sd.InputStream") as stream,
        ):
            with self.assertRaises(ValueError):
                WhisperAudioManager(device_id=3, channels=2).create_stream()
            stream.assert_not_called()
