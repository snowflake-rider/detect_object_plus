"""User-visible setup behavior without touching hardware or real preferences."""

import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from odia.desktop.settings import (
    DeviceSnapshot,
    SettingsPanel,
    camera_identity,
    discover_devices,
)
from odia.devices.audio import AudioInputInfo

CAMERA = SimpleNamespace(index=0, name="Test camera", path="camera-1", backend=1200)
MIC = AudioInputInfo(1, "Test microphone", 1, 48000)
SNAPSHOT = DeviceSnapshot((CAMERA,), (MIC,))


def wait_until(condition, timeout=3):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        QTest.qWait(10)
    if not condition():
        raise AssertionError("Timed out waiting for asynchronous completion")


class SettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = QSettings(
            str(Path(self.tmp.name) / "settings.ini"), QSettings.Format.IniFormat
        )
        self.panel = SettingsPanel(settings=self.settings, discover=lambda: SNAPSHOT)
        self.addCleanup(self.panel.close)

    def test_refresh_returns_current_devices_and_enables_start(self):
        self.panel.refresh()
        self.assertFalse(self.panel.start_button.isEnabled())
        self.panel.refresh()  # repeated refresh must not create another worker
        wait_until(lambda: not self.panel.busy and self.panel.worker is None)
        self.assertEqual(self.panel.camera.count(), 1)
        self.assertTrue(self.panel.start_button.isEnabled())

    def test_no_microphone_still_allows_text_control(self):
        self.panel.apply_snapshot(DeviceSnapshot((CAMERA,), ()))
        contexts = []
        self.panel.start_requested.connect(contexts.append)
        self.panel.start_session()
        self.assertIsNone(contexts[0].audio_input)
        self.assertEqual(contexts[0].camera.info.index, 0)

    def test_no_camera_blocks_start_with_recovery_message(self):
        self.panel.apply_snapshot(DeviceSnapshot((), (MIC,)))
        self.assertFalse(self.panel.start_button.isEnabled())
        self.assertIn("No camera", self.panel.status.text())
        contexts = []
        self.panel.start_requested.connect(contexts.append)
        self.panel.start_session()
        self.assertEqual(contexts, [])

    def test_saved_identity_resolves_to_new_device_index(self):
        self.panel.apply_snapshot(SNAPSHOT)
        self.panel.microphone.setCurrentIndex(1)
        self.panel.voice.setCurrentIndex(1)
        self.panel.start_session()
        moved = SimpleNamespace(
            index=7, name=CAMERA.name, path=CAMERA.path, backend=1200
        )
        restored = SettingsPanel(settings=self.settings)
        self.addCleanup(restored.close)
        restored.apply_snapshot(DeviceSnapshot((moved,), (MIC,)))
        self.assertEqual(restored.camera.currentData().index, 7)
        self.assertEqual(restored.microphone.currentData().name, MIC.name)
        self.assertEqual(restored.voice.currentData(), "whisper_tiny_ko")

    def test_missing_saved_camera_requires_explicit_selection(self):
        self.settings.setValue("camera", "missing-camera")
        self.panel.apply_snapshot(SNAPSHOT)
        self.assertEqual(self.panel.camera.currentIndex(), -1)
        self.assertFalse(self.panel.start_button.isEnabled())
        self.assertIn("saved camera is unavailable", self.panel.status.text())
        self.panel.camera.setCurrentIndex(0)
        self.assertTrue(self.panel.start_button.isEnabled())

    def test_missing_saved_microphone_falls_back_to_off(self):
        self.settings.setValue("microphone", "disconnected microphone")
        self.panel.apply_snapshot(SNAPSHOT)
        self.assertIsNone(self.panel.microphone.currentData())
        self.assertIn("saved microphone is unavailable", self.panel.status.text())

    def test_audio_discovery_failure_does_not_hide_camera(self):
        with (
            patch("odia.desktop.settings.Camera.list_devices", return_value=[CAMERA]),
            patch(
                "odia.desktop.settings.AudioInput.list_devices",
                side_effect=RuntimeError("audio unavailable"),
            ),
        ):
            result = discover_devices()
        self.assertEqual(result.cameras, (CAMERA,))
        self.assertEqual(result.microphones, ())
        self.assertIn("audio unavailable", result.errors[0])

    def test_discovery_exception_allows_retry(self):
        def fail():
            raise RuntimeError("device query failed")

        self.panel._discover = fail
        self.panel.refresh()
        wait_until(lambda: self.panel.worker is None)
        self.assertIn("device query failed", self.panel.status.text())
        self.panel._discover = lambda: SNAPSHOT
        self.panel.refresh()
        wait_until(lambda: self.panel.worker is None)
        self.assertTrue(self.panel.start_button.isEnabled())

    def test_camera_identity_ignores_unstable_index(self):
        self.assertEqual(
            camera_identity(CAMERA),
            camera_identity(
                SimpleNamespace(index=8, name="Renamed", path="camera-1", backend=1200)
            ),
        )

    def test_finished_worker_remains_owned_until_completion_signal_is_handled(self):
        self.panel.refresh()
        worker = self.panel.worker
        self.assertTrue(worker.wait(3000))
        self.panel.refresh()
        self.assertIs(self.panel.worker, worker)
        wait_until(lambda: self.panel.worker is None)
        self.assertTrue(self.panel.start_button.isEnabled())
