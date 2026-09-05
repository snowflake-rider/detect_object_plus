"""Capture a repeatable Qt walkthrough with synthetic or recorded image input.

This driver operates the real controls. It never opens camera/microphone devices
or invokes Story. --image runs actual YOLO on a repeated local image.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path

import cv2
from cv2_enumerate_cameras.camera_info import CameraInfo
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from benchmarks.evaluate import environment
from odia.desktop.app import ApplicationWindow
from odia.desktop.camera_video import CameraVideoStream
from odia.desktop.fake_video import FakeVideoStream
from odia.desktop.runtime_window import RuntimeWindow
from odia.desktop.settings import DeviceSnapshot, SettingsPanel
from odia.desktop.yolo_detection import YoloDetector
from odia.story.session import SessionRecorder


class ImageReplay:
    """Replay an unchanged fixture at a bounded rate; never access live devices."""

    def __init__(self, image):
        self.image = image

    def isOpened(self):
        return True

    def read(self):
        time.sleep(0.08)
        return True, self.image.copy()

    def release(self):
        pass


def wait_until(condition, timeout=30):
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() >= deadline:
            raise TimeoutError("Walkthrough stage did not complete")
        QApplication.processEvents()
        time.sleep(0.01)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path)
    parser.add_argument(
        "--speech-report",
        type=Path,
        help="Replay a measured transcript; does not open a microphone",
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="GIF destination; requires ffmpeg"
    )
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    image = cv2.imread(str(args.image)) if args.image else None
    if args.image and image is None:
        parser.error("Could not read fixture image")
    speech = json.loads(args.speech_report.read_text()) if args.speech_report else None
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "environment": environment(),
        "input": args.image.name if args.image else "synthetic",
        "scope": "Recorded image replay and optionally a precomputed transcript; no live camera/microphone or Story request",
        "stages": [],
    }
    if image is not None:
        report["pixel_sha256"] = hashlib.sha256(image.tobytes()).hexdigest()
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        camera = CameraInfo(0, f"Replay: {report['input']}", "fixture", None, None, 0)
        panel = SettingsPanel(
            settings=QSettings(str(root / "prefs.ini"), QSettings.Format.IniFormat),
            discover=lambda: DeviceSnapshot((camera,), ()),
        )

        def runtime_factory(context):
            if image is None:
                stream = FakeVideoStream()
                context = None
            else:
                stream = CameraVideoStream(
                    index=0,
                    backend=0,
                    name="Recorded image replay",
                    capture_factory=lambda *_: ImageReplay(image),
                    detector=YoloDetector(
                        context.models.vision_id,
                        supported_classes=("person", "bus", "bicycle"),
                    ),
                )
            return RuntimeWindow(
                context=context,
                video_stream=stream,
                session_recorder=SessionRecorder(root / "sessions"),
            )

        window = ApplicationWindow(
            settings_panel=panel, runtime_factory=runtime_factory
        )
        window.resize(1280, 900)
        window.show()
        frames = []
        timer = QTimer()
        timer.setInterval(125)

        def capture():
            path = root / f"frame-{len(frames):04d}.png"
            if not window.grab().save(str(path)):
                raise OSError("Could not capture walkthrough frame")
            frames.append(path)

        timer.timeout.connect(capture)

        def stage(label, duration=1000):
            print(label, flush=True)
            window.statusBar().showMessage(label)
            capture()
            timer.start()
            deadline = time.monotonic() + duration / 1000
            while time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.01)
            timer.stop()
            report["stages"].append({"name": label, "frame": len(frames) - 1})

        try:
            wait_until(lambda: panel.worker is None and panel.start_button.isEnabled())
            stage("1 / Settings — recorded fixture, no live devices")
            panel.start_button.click()
            runtime = window.runtime
            wait_until(lambda: runtime._current_frame is not None, timeout=90)
            stage(
                "2 / Actual YOLO inference on a recorded image"
                if image is not None
                else "2 / Synthetic preview"
            )
            runtime.view.command_input.setText("사람을 찾아줘")
            QTest.mouseClick(runtime.view.send_command, Qt.MouseButton.LeftButton)
            wait_until(lambda: runtime.view.target_summary.text() == "person")
            stage("3 / Typed Korean instruction → person", 1400)
            if speech:
                transcript = speech["results"][0]["text"]
                runtime.receive_transcript(transcript)
                wait_until(lambda: "bus" in runtime.view.target_summary.text())
                report["transcript"] = {
                    "text": transcript,
                    "source": args.speech_report.name,
                }
                stage("4 / Recorded Whisper result — synthesized Korean voice", 1800)
            runtime.view.toggle_preview.click()
            wait_until(lambda: not runtime.video_stream.is_running)
            stage("5 / Pause — camera worker resources released")
            runtime.view.toggle_preview.click()
            wait_until(
                lambda: runtime.view.camera_runtime_status.text() == "Streaming",
                timeout=90,
            )
            stage("6 / Resume — selected targets restored", 1200)
            runtime.view.runtime_settings.click()
            wait_until(lambda: window.runtime is None and panel.worker is None)
            stage("7 / Reconfigure — returned after all workers stopped")
            report["shutdown_completed"] = True
        finally:
            timer.stop()
            window.close()
            wait_until(lambda: window.runtime is None and not panel.busy, timeout=130)
            app.processEvents()
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-framerate",
                "8",
                "-i",
                str(root / "frame-%04d.png"),
                "-filter_complex",
                "scale=960:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse",
                "-loop",
                "0",
                str(args.output),
            ],
            check=True,
        )
        report["frames"] = len(frames)
        report["fps"] = 8
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"Saved walkthrough: {args.output}")


if __name__ == "__main__":
    main()
