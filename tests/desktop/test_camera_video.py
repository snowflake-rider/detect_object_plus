"""Tests for streaming a selected camera into the PySide interface."""

from __future__ import annotations

import os
import threading
import time
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from odia.desktop.camera_video import CameraVideoStream
from odia.desktop.yolo_detection import Detection


class MemoryCapture:
    """Small in-memory replacement for the external OpenCV camera boundary."""

    def __init__(self, frame: np.ndarray, *, opened: bool = True) -> None:
        self.frame = frame
        self.opened = opened
        self.released = False

    def isOpened(self) -> bool:
        return self.opened

    def read(self):
        time.sleep(0.005)
        return True, self.frame.copy()

    def release(self) -> None:
        self.released = True


class RecordingCaptureFactory:
    def __init__(self, capture: MemoryCapture) -> None:
        self.capture = capture
        self.calls: list[tuple[int, int]] = []

    def __call__(self, index: int, backend: int) -> MemoryCapture:
        self.calls.append((index, backend))
        return self.capture


class MemoryDetector:
    """In-memory boundary used instead of loading model weights in this test."""

    device_name = "Test accelerator"

    def __init__(self) -> None:
        self.loaded = False
        self.closed = False
        self.processed_frames = 0
        self.active_classes: tuple[str, ...] | None = None

    def load(self) -> None:
        self.loaded = True

    def set_classes(self, classes: tuple[str, ...]) -> None:
        self.active_classes = classes

    def process(self, frame: np.ndarray):
        self.processed_frames += 1
        annotated = frame.copy()
        annotated.fill(255)
        return annotated, [
            Detection(
                bounds=(0, 0, 1, 1),
                class_name="person",
                confidence=0.876,
            )
        ]

    def close(self) -> None:
        self.closed = True


class CameraVideoStreamTests(unittest.TestCase):
    """Verify frames and cleanup at the real-camera stream boundary."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    @staticmethod
    def wait_until(condition, timeout: float = 2.0) -> None:
        deadline = time.monotonic() + timeout
        while not condition() and time.monotonic() < deadline:
            QTest.qWait(20)

    def test_selected_camera_emits_frames_and_releases_capture(self) -> None:
        capture = MemoryCapture(
            np.array([[[255, 0, 0]]], dtype=np.uint8),
        )
        capture_factory = RecordingCaptureFactory(capture)
        received_frames = []
        stream = CameraVideoStream(
            index=3,
            backend=1200,
            name="Studio Camera",
            capture_factory=capture_factory,
        )
        stream.frame_ready.connect(lambda image: received_frames.append(image))

        stream.start()
        self.wait_until(lambda: bool(received_frames))
        stream.stop()
        self.assertTrue(stream.wait(2000))
        self.application.processEvents()

        self.assertEqual(capture_factory.calls, [(3, 1200)])
        self.assertGreaterEqual(len(received_frames), 1)
        self.assertEqual(received_frames[0].pixelColor(0, 0), QColor(0, 0, 255))
        self.assertTrue(capture.released)
        self.assertFalse(stream.is_running)

    def test_detector_runs_in_stream_and_reports_percentage_summary(self) -> None:
        capture = MemoryCapture(np.zeros((4, 4, 3), dtype=np.uint8))
        detector = MemoryDetector()
        model_statuses = []
        detection_summaries = []
        detection_frames = []
        preview_frames = []
        stream = CameraVideoStream(
            index=3,
            backend=1200,
            name="Studio Camera",
            capture_factory=RecordingCaptureFactory(capture),
            detector=detector,
        )
        stream.model_status.connect(lambda status: model_statuses.append(status))
        stream.frame_ready.connect(preview_frames.append)
        stream.detections_ready.connect(
            lambda count, summary: detection_summaries.append((count, summary))
        )
        stream.detection_frame_ready.connect(
            lambda image, detections: detection_frames.append((image, detections))
        )

        stream.start()
        self.wait_until(lambda: detector.processed_frames >= 1)
        stream.stop()
        self.assertTrue(stream.wait(2000))
        self.application.processEvents()

        self.assertTrue(detector.loaded)
        self.assertGreaterEqual(detector.processed_frames, 1)
        self.assertTrue(detector.closed)
        self.assertIn("Ready · Test accelerator", model_statuses)
        self.assertIn((1, "PERSON 88%"), detection_summaries)
        self.assertGreaterEqual(len(detection_frames), 1)
        image, detections = detection_frames[0]
        self.assertFalse(image.isNull())
        self.assertEqual(image.pixelColor(0, 0), QColor(0, 0, 0))
        self.assertEqual(preview_frames[0].pixelColor(0, 0), QColor(255, 255, 255))
        self.assertEqual(detections[0].class_name, "person")

    def test_keyword_queue_reports_pending_and_activated_classes(self) -> None:
        capture = MemoryCapture(np.zeros((4, 4, 3), dtype=np.uint8))
        detector = MemoryDetector()
        queue_updates: list[tuple[str, ...]] = []
        active_updates: list[tuple[str, ...]] = []
        stream = CameraVideoStream(
            index=3,
            backend=1200,
            name="Studio Camera",
            capture_factory=RecordingCaptureFactory(capture),
            detector=detector,
        )
        stream.keyword_queue_changed.connect(queue_updates.append)
        stream.active_classes_changed.connect(active_updates.append)

        stream.set_classes(("person", "backpack"))

        self.assertEqual(stream.pending_classes, ("person", "backpack"))
        self.assertEqual(queue_updates, [("person", "backpack")])

        stream.start()
        self.wait_until(lambda: detector.active_classes is not None)
        stream.stop()
        self.assertTrue(stream.wait(2000))
        self.application.processEvents()

        self.assertIsNone(stream.pending_classes)
        self.assertEqual(detector.active_classes, ("person", "backpack"))
        self.assertIn((), queue_updates)
        self.assertIn(("person", "backpack"), active_updates)


class CameraLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def test_stop_during_model_load_is_nonblocking_and_releases_model(self):
        entered = threading.Event()
        release = threading.Event()

        class SlowDetector(MemoryDetector):
            def load(self):
                entered.set()
                release.wait(3)
                super().load()

        detector = SlowDetector()
        factory = RecordingCaptureFactory(
            MemoryCapture(np.zeros((4, 4, 3), dtype=np.uint8))
        )
        stream = CameraVideoStream(
            index=0,
            backend=0,
            name="Camera",
            capture_factory=factory,
            detector=detector,
        )
        stream.start()
        CameraVideoStreamTests.wait_until(entered.is_set)
        try:
            started = time.monotonic()
            stream.stop()
            self.assertLess(time.monotonic() - started, 0.1)
            self.assertTrue(stream.is_running)
        finally:
            release.set()
            self.assertTrue(stream.wait(3000))
        self.assertTrue(detector.closed)
        self.assertEqual(factory.calls, [])

    def test_camera_open_failure_releases_model_and_allows_restart(self):
        capture = MemoryCapture(np.zeros((4, 4, 3), dtype=np.uint8), opened=False)
        detector = MemoryDetector()
        stream = CameraVideoStream(
            index=0,
            backend=0,
            name="Camera",
            capture_factory=RecordingCaptureFactory(capture),
            detector=detector,
        )
        stream.start()
        self.assertTrue(stream.wait(3000))
        self.assertTrue(detector.closed)
        self.assertTrue(capture.released)
        capture.opened = True
        stream.set_classes(("person",))
        stream.start()
        CameraVideoStreamTests.wait_until(lambda: detector.processed_frames > 0)
        stream.stop()
        self.assertTrue(stream.wait(3000))
        self.assertEqual(detector.active_classes, ("person",))

    def test_camera_read_error_releases_resources(self):
        class BrokenCapture(MemoryCapture):
            def read(self):
                return False, None

        capture = BrokenCapture(np.zeros((4, 4, 3), dtype=np.uint8))
        detector = MemoryDetector()
        stream = CameraVideoStream(
            index=0,
            backend=0,
            name="Camera",
            capture_factory=RecordingCaptureFactory(capture),
            detector=detector,
        )
        errors = []
        stream.error.connect(errors.append)
        stream.start()
        self.assertTrue(stream.wait(3000))
        self.application.processEvents()
        self.assertTrue(capture.released)
        self.assertTrue(detector.closed)
        self.assertTrue(any("stopped providing frames" in error for error in errors))

    def test_latest_command_wins_when_loading_or_restarting(self):
        for restart in (False, True):
            with self.subTest(restart=restart):
                detector = MemoryDetector()
                stream = CameraVideoStream(
                    index=0,
                    backend=0,
                    name="Camera",
                    capture_factory=lambda *_: MemoryCapture(
                        np.zeros((4, 4, 3), dtype=np.uint8)
                    ),
                    detector=detector,
                )
                stream.set_classes(("person",))
                if restart:
                    stream.start()
                    try:
                        CameraVideoStreamTests.wait_until(
                            lambda: detector.active_classes == ("person",)
                        )
                        self.assertEqual(detector.active_classes, ("person",))
                    finally:
                        stream.stop()
                        self.assertTrue(stream.wait(3000))
                    self.assertIsNone(stream.pending_classes)

                entered = threading.Event()
                release = threading.Event()
                original_lock = stream._pending_classes_lock

                class InterleavedLock:
                    """Queue a newer UI command before the worker takes the lock."""

                    def __enter__(self):
                        if stream.currentThread() is stream and not entered.is_set():
                            entered.set()
                            if not release.wait(3):
                                raise RuntimeError("Timed out releasing camera worker")
                        return original_lock.__enter__()

                    def __exit__(self, *args):
                        return original_lock.__exit__(*args)

                stream._pending_classes_lock = InterleavedLock()
                stream.start()
                try:
                    self.assertTrue(entered.wait(3))
                    stream.set_classes(("chair",))
                    self.assertEqual(stream.pending_classes, ("chair",))
                    release.set()
                    CameraVideoStreamTests.wait_until(
                        lambda: detector.active_classes == ("chair",)
                    )
                    self.assertEqual(detector.active_classes, ("chair",))
                finally:
                    release.set()
                    stream.stop()
                    self.assertTrue(stream.wait(3000))


if __name__ == "__main__":
    unittest.main(verbosity=2)
