"""Single-window start, retry, reconfigure and asynchronous shutdown contracts."""

import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from odia.desktop.app import ApplicationWindow
from odia.desktop.fake_video import FakeVideoStream
from odia.desktop.runtime_window import RuntimeWindow
from odia.desktop.settings import SettingsPanel
from odia.story.worker import StoryWorker
from tests.desktop.test_settings import SNAPSHOT, wait_until


class ApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict("os.environ", {"ODIA_DATA_DIR": self.tmp.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.panel = SettingsPanel(
            settings=QSettings(
                str(Path(self.tmp.name) / "prefs.ini"), QSettings.Format.IniFormat
            ),
            discover=lambda: SNAPSHOT,
        )
        self.window = ApplicationWindow(
            settings_panel=self.panel,
            runtime_factory=lambda **kw: RuntimeWindow(
                video_stream=FakeVideoStream(), **kw
            ),
        )
        self.window.show()
        wait_until(
            lambda: self.panel.worker is None and self.panel.start_button.isEnabled()
        )

    def tearDown(self):
        self.window.close()
        wait_until(lambda: not self.window.isVisible())
        self.app.processEvents()

    def test_launch_opens_settings_without_runtime_or_tui(self):
        self.assertIsNone(self.window.runtime)
        self.assertIs(self.window.pages.currentWidget(), self.panel)
        self.assertTrue(self.panel.isVisible())

    def test_start_reconfigure_restart_keeps_one_runtime(self):
        self.panel.start_session()
        first = self.window.runtime
        self.assertIsNotNone(first)
        self.assertIs(self.window.pages.currentWidget(), first)
        self.assertIsNone(first.session.voice)
        self.window.start_session(None)
        self.assertIs(self.window.runtime, first)
        stopped = []
        first.shutdown_complete.connect(
            lambda: stopped.append(not first.video_stream.is_running)
        )
        first.reconfigure_requested.emit()
        wait_until(lambda: self.window.runtime is None and self.panel.worker is None)
        self.assertEqual(stopped, [True])
        self.panel.start_session()
        self.assertIsNotNone(self.window.runtime)
        self.assertIsNot(self.window.runtime, first)

    def test_failed_start_can_retry_from_settings(self):
        original = self.window._runtime_factory
        self.window._runtime_factory = lambda **kw: (_ for _ in ()).throw(
            RuntimeError("start failed")
        )
        self.panel.start_session()
        self.assertIsNone(self.window.runtime)
        self.assertIn("start failed", self.panel.status.text())
        self.window._runtime_factory = original
        self.panel.start_session()
        self.assertIsNotNone(self.window.runtime)

    def test_rejected_negative_instruction_preserves_pending_targets(self):
        self.panel.start_session()
        runtime = self.window.runtime
        runtime._apply_instruction("사람", source="Typed")
        before = runtime.video_stream.pending_classes
        active_before = runtime.findChild(QLabel, "target-summary").text()
        for command in ("사람 말고 의자", "사람을 찾아주지 마", "no person"):
            with self.subTest(command=command):
                runtime._apply_instruction(command, source="Typed")
                self.assertEqual(runtime.video_stream.pending_classes, before)
                self.assertEqual(
                    runtime.findChild(QLabel, "target-summary").text(), active_before
                )
                self.assertIn(
                    "negative commands",
                    runtime.findChild(QLabel, "keyword-queue-summary").text(),
                )

    def test_close_during_story_work_does_not_block_ui(self):
        self.panel.start_session()
        release = threading.Event()
        entered = threading.Event()

        class SlowStory:
            def generate(self, path):
                entered.set()
                release.wait(3)
                raise RuntimeError("cancelled test operation")

        runtime = self.window.runtime
        worker = StoryWorker(SlowStory(), Path(self.tmp.name), parent=runtime)
        runtime.story._story_worker = worker
        worker.finished.connect(runtime.story._story_worker_finished)
        worker.start()
        wait_until(entered.is_set)
        heartbeat = []
        timer = QTimer()
        timer.setInterval(10)
        timer.timeout.connect(lambda: heartbeat.append(True))
        timer.start()
        try:
            started = time.monotonic()
            self.window.close()
            self.assertLess(time.monotonic() - started, 0.1)
            wait_until(lambda: bool(heartbeat), timeout=1)
            self.assertGreater(len(heartbeat), 0)
            self.assertTrue(self.window.isVisible())
            release.set()
            wait_until(lambda: not self.window.isVisible())
        finally:
            release.set()
            from shiboken6 import isValid

            if isValid(worker):
                worker.wait(3000)
            timer.stop()

    def test_quit_button_closes_application(self):
        self.panel.start_session()
        self.window.runtime.findChild(QPushButton, "quit-runtime").click()
        wait_until(lambda: not self.window.isVisible())

    def test_main_routes_directly_to_desktop(self):
        from odia.main import main

        with patch("odia.desktop.app.run_desktop_app", return_value=0) as launch:
            self.assertEqual(main([]), 0)
            launch.assert_called_once_with(demo=False, arguments=[])
