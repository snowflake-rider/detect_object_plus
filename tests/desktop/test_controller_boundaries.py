"""Exercise composed shutdown and immutable input across asynchronous Story work."""

import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from odia.desktop.fake_video import FakeVideoStream
from odia.desktop.runtime_window import RuntimeWindow
from odia.desktop.yolo_detection import Detection
from odia.story.generator import StoryResult
from odia.story.session import SessionRecorder
from tests.desktop.test_settings import wait_until


class ControlledGenerator:
    def __init__(self):
        self.entered = threading.Event()
        self.release = threading.Event()
        self.calls = 0

    def generate(self, session_dir):
        self.calls += 1
        self.entered.set()
        if not self.release.wait(3):
            raise RuntimeError("Test generator was not released")
        payload = json.loads((session_dir / "events.json").read_text())
        return StoryResult(
            "Example",
            "Synthetic result",
            session_dir / payload["detections"][0]["crop"],
        )


class ControllerBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.recorder = SessionRecorder(
            Path(self.tmp.name), session_id="boundary-test", cooldown_seconds=0
        )
        self.generator = ControlledGenerator()
        self.window = RuntimeWindow(
            video_stream=FakeVideoStream(),
            session_recorder=self.recorder,
            story_generator=self.generator,
        )
        self.window._apply_instruction("사람", source="Typed")
        self.image = QImage(16, 12, QImage.Format.Format_RGB32)
        self.image.fill(QColor("blue"))
        self.detections = [Detection((0, 0, 12, 10), "person", 0.9)]
        self.window.video_stream.detection_frame_ready.emit(self.image, self.detections)
        self.window.story._generate_story()
        self.assertTrue(self.generator.entered.wait(1))

    def tearDown(self):
        self.generator.release.set()
        self.window.close()
        wait_until(lambda: not self.window.story.busy)
        self.app.processEvents()
        self.tmp.cleanup()

    def test_story_input_is_frozen_while_local_target_changes_continue(self):
        manifest = self.recorder.session_dir / "events.json"
        before = manifest.read_bytes()
        self.window._apply_instruction("자전거", source="Typed")
        self.window.video_stream.detection_frame_ready.emit(self.image, self.detections)
        self.assertEqual(manifest.read_bytes(), before)
        self.assertEqual(self.window.video_stream.pending_classes, ("bicycle",))
        self.generator.release.set()
        wait_until(lambda: not self.window.story.busy)
        self.assertNotEqual(manifest.read_bytes(), before)
        count = len(self.recorder.crop_paths)
        self.window.video_stream.detection_frame_ready.emit(
            self.image, [Detection((0, 0, 12, 10), "bicycle", 0.9)]
        )
        self.assertEqual(len(self.recorder.crop_paths), count + 1)

    def test_completed_thread_remains_busy_until_finished_delivery_and_blocks_close(
        self,
    ):
        worker = self.window.story._story_worker
        self.generator.release.set()
        # The test intentionally withholds event delivery after native thread exit.
        self.assertTrue(worker.wait(1000))
        self.assertFalse(worker.isRunning())
        self.window.story._generate_story()
        self.assertIs(self.window.story._story_worker, worker)
        self.assertEqual(self.generator.calls, 1)
        completed = []
        self.window.shutdown_complete.connect(lambda: completed.append(True))
        self.window.request_stop()
        self.assertTrue(self.window.session.closed)
        self.assertEqual(completed, [])
        wait_until(lambda: not self.window.story.busy)
        self.assertEqual(completed, [True])
        self.window.request_stop()
        self.assertEqual(completed, [True])

    def test_late_inputs_after_stop_do_not_change_targets_or_story(self):
        before = (self.recorder.session_dir / "events.json").read_bytes()
        self.window.request_stop()
        self.window.receive_transcript("자전거")
        self.window.video_stream.detection_frame_ready.emit(self.image, self.detections)
        self.window.display_frame(self.image)
        self.assertEqual(
            (self.recorder.session_dir / "events.json").read_bytes(), before
        )
        self.assertEqual(self.window.view.live_status.text(), "Stopping…")

    def test_view_construction_failure_releases_parser_before_propagating(self):
        with (
            patch("odia.desktop.runtime_session.ObjectCommandParser") as parser,
            patch(
                "odia.desktop.runtime_window.RuntimeView",
                side_effect=ValueError("view failed"),
            ),
        ):
            with self.assertRaisesRegex(ValueError, "view failed"):
                RuntimeWindow(video_stream=FakeVideoStream())
        parser.return_value.__exit__.assert_called_once_with(None, None, None)
