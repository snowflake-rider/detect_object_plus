"""Exercise voice worker ownership with controlled blocking operations."""

from pathlib import Path
import tempfile
import threading
import time
import unittest

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from odia.desktop.app import ApplicationWindow
from odia.desktop.settings import SettingsPanel
from odia.desktop.whisper_stream import WhisperStream
from tests.desktop.test_settings import SNAPSHOT, wait_until


class ControlledVoiceManager:
    def __init__(self, phase="load", fail_stream=False):
        self.phase = phase
        self.fail_stream = fail_stream
        self.entered = threading.Event()
        self.release = threading.Event()
        self.closed = False
        self.stream_created = False

    def block(self, phase):
        if self.phase == phase:
            self.entered.set()
            if not self.release.wait(3):
                raise RuntimeError("Test operation timed out")

    def load_model(self):
        self.block("load")

    def create_stream(self):
        self.stream_created = True
        if self.fail_stream:
            raise OSError("Microphone unavailable")

    def start(self):
        pass

    def get_transcribed_text(self, timeout=None):
        self.block("transcribe")
        time.sleep(0.005)
        return None

    def close(self):
        self.block("cleanup")
        self.closed = True


class WhisperLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_stream(self, managers):
        calls = []

        def factory(*args, **kwargs):
            manager = managers[len(calls)]
            calls.append(manager)
            return manager

        stream = WhisperStream(model_id="test", device_id=1, manager_factory=factory)

        def finish():
            for manager in managers:
                manager.release.set()
            if isValid(stream):
                stream.stop()
                self.assertTrue(stream.wait(3000))

        self.addCleanup(finish)
        return stream, calls

    def test_stop_during_load_retains_owner_until_cleanup_and_allows_restart(self):
        first = ControlledVoiceManager()
        second = ControlledVoiceManager()
        stream, calls = self.make_stream([first, second])
        stream.start()
        wait_until(first.entered.is_set)
        started = time.monotonic()
        stream.stop()
        self.assertLess(time.monotonic() - started, 0.1)
        stream.start()
        self.assertEqual(calls, [first])
        first.release.set()
        wait_until(lambda: not stream.is_running)
        self.assertTrue(first.closed)
        self.assertFalse(first.stream_created)
        stream.start()
        wait_until(second.entered.is_set)
        self.assertEqual(calls, [first, second])

    def test_microphone_start_failure_releases_manager_and_can_retry(self):
        first = ControlledVoiceManager(phase=None, fail_stream=True)
        second = ControlledVoiceManager()
        stream, calls = self.make_stream([first, second])
        errors = []
        stream.error.connect(errors.append)
        stream.start()
        wait_until(lambda: first.closed and not stream.is_running)
        self.app.processEvents()
        self.assertTrue(any("Microphone unavailable" in error for error in errors))
        stream.start()
        wait_until(second.entered.is_set)
        self.assertEqual(len(calls), 2)

    def test_close_and_reconfigure_remain_responsive_during_voice_work(self):
        for action, phase in (("close", "transcribe"), ("reconfigure", "cleanup")):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as temp:
                panel = SettingsPanel(
                    settings=QSettings(
                        str(Path(temp) / "settings.ini"), QSettings.IniFormat
                    ),
                    discover=lambda: SNAPSHOT,
                )
                window = ApplicationWindow(settings_panel=panel, demo=True)
                manager = ControlledVoiceManager(phase=phase)
                stream, _ = self.make_stream([manager])
                runtime = window.runtime
                stream.setParent(runtime)
                runtime._whisper_stream = stream
                window.show()
                stream.start()
                if phase == "cleanup":
                    stream.stop()
                wait_until(manager.entered.is_set)
                heartbeat = []
                timer = QTimer()
                timer.timeout.connect(lambda: heartbeat.append(True))
                timer.start(10)
                try:
                    started = time.monotonic()
                    window.close() if action == "close" else window.show_settings()
                    self.assertLess(time.monotonic() - started, 0.1)
                    QTest.qWait(60)
                    self.assertTrue(heartbeat)
                    self.assertIs(window.runtime, runtime)
                    self.assertTrue(window.isVisible())
                    manager.release.set()
                    wait_until(lambda: window.runtime is None)
                    self.assertTrue(manager.closed)
                    if action == "close":
                        wait_until(lambda: not window.isVisible())
                    else:
                        wait_until(lambda: panel.worker is None)
                        self.assertIs(window.pages.currentWidget(), panel)
                finally:
                    manager.release.set()
                    timer.stop()
                    window.close()
                    wait_until(lambda: not window.isVisible())

    def test_close_waits_responsively_for_device_discovery(self):
        manager = ControlledVoiceManager()

        def discover():
            manager.block("load")
            return SNAPSHOT

        with tempfile.TemporaryDirectory() as temp:
            panel = SettingsPanel(
                settings=QSettings(
                    str(Path(temp) / "settings.ini"), QSettings.IniFormat
                ),
                discover=discover,
            )
            window = ApplicationWindow(settings_panel=panel)
            window.show()
            wait_until(manager.entered.is_set)
            try:
                started = time.monotonic()
                window.close()
                self.assertLess(time.monotonic() - started, 0.1)
                self.assertTrue(window.isVisible())
                manager.release.set()
                wait_until(lambda: not window.isVisible())
            finally:
                manager.release.set()
                wait_until(lambda: not panel.busy)
                window.close()
