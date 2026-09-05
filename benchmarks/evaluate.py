"""Reproduce local pipeline timings and a controlled command-backlog experiment.

No camera, microphone or external Story request is opened. Use --vision to load
real YOLO weights and --compare-cache to include text encoder initialization.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import statistics
import subprocess
import time
from collections.abc import Callable
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtWidgets import QApplication

from odia.desktop.camera_video import CameraVideoStream
from odia.desktop.frame_image import frame_to_qimage
from odia.speech.commands import ObjectCommandParser


def summary(samples: list[float]) -> dict:
    """Summarize milliseconds with a nearest-rank p95 and retained raw samples."""
    if not samples:
        raise ValueError("At least one measurement is required")
    return {
        "iterations": len(samples),
        "median_ms": statistics.median(samples),
        "p95_ms": sorted(samples)[math.ceil(0.95 * len(samples)) - 1],
        "samples_ms": samples,
    }


def timed(
    operation: Callable, synchronize: Callable = lambda: None
) -> tuple[object, float]:
    synchronize()
    start = time.perf_counter()
    result = operation()
    synchronize()
    return result, (time.perf_counter() - start) * 1000


def measure(
    operation: Callable,
    repetitions: int,
    synchronize: Callable = lambda: None,
    warmup: int = 3,
) -> dict:
    for _ in range(warmup):
        operation()
    result = summary([timed(operation, synchronize)[1] for _ in range(repetitions)])
    result["warmup"] = warmup
    return result


def environment() -> dict:
    """Record the environment and whether the tested source contains local edits."""
    root = Path(__file__).resolve().parents[1]

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    source = hashlib.sha256()
    for directory in ("src", "benchmarks", "tools"):
        for path in sorted((root / directory).rglob("*.py")):
            source.update(str(path.relative_to(root)).encode())
            source.update(path.read_bytes())
    return {
        "source_tree_sha256": source.hexdigest(),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "revision": git("rev-parse", "HEAD"),
        "dirty": bool(git("status", "--porcelain")),
        "packages": {
            name: version(name)
            for name in ("torch", "ultralytics", "PySide6", "numpy", "openai-whisper")
        },
    }


class SingleFrameCapture:
    """Supply one controlled frame to the production camera worker loop."""

    def __init__(self):
        self.consumed = False

    def isOpened(self):
        return True

    def read(self):
        if self.consumed:
            return False, None
        self.consumed = True
        return True, np.zeros((32, 32, 3), dtype=np.uint8)

    def release(self):
        pass


class RecordingDetector:
    """Record target applications without simulating any inference latency."""

    device_name = "Injected recorder (no model)"

    def __init__(self):
        self.applied = []

    def load(self):
        pass

    def set_classes(self, classes):
        self.applied.append(classes)

    def process(self, frame):
        return frame, []

    def close(self):
        pass


def command_backlog() -> dict:
    """Measure semantic convergence for a burst before the next available frame."""
    commands = [("person",), ("bicycle",), ("cup",)] * 10
    detector = RecordingDetector()
    stream = CameraVideoStream(
        index=0,
        backend=0,
        name="Controlled replay",
        capture_factory=lambda *_: SingleFrameCapture(),
        detector=detector,
    )
    for command in commands:
        stream.set_classes(command)
    # Run synchronously on this benchmark thread; this is the production consume loop.
    stream.run()
    if detector.applied != [commands[-1]]:
        raise AssertionError(f"Latest command did not converge: {detector.applied}")
    return {
        "input_commands": len(commands),
        "input_pattern": [list(x) for x in commands[:3]],
        "condition": "All commands arrive before the next frame; no timing claims",
        "production_latest": {
            "applications": len(detector.applied),
            "superseded": len(commands) - 1,
            "final_targets": list(detector.applied[-1]),
        },
        "fifo_reference": {
            "applications": len(commands),
            "superseded": 0,
            "final_targets": list(commands[-1]),
        },
        "interpretation": "Different semantics: latest intent avoids obsolete work; FIFO preserves every command.",
    }


def vision_measurements(
    frame: np.ndarray, repetitions: int, compare_cache: bool
) -> dict:
    import torch

    from odia.models.model_config import load_yolo_world_config
    from odia.models.yolo_world import YoloWorldDetector

    classes = ("person", "bus", "bicycle")
    config = load_yolo_world_config()
    detector = YoloWorldDetector()

    def synchronize():
        if detector.device == "mps":
            torch.mps.synchronize()
        elif detector.device.startswith("cuda"):
            torch.cuda.synchronize()

    try:
        _, load_ms = timed(detector.load, synchronize)
        _, cache_ms = timed(
            lambda: detector.cache_class_embeddings(classes), synchronize
        )
        detector.activate_cached_classes(classes)
        (boxes, names), first_ms = timed(lambda: detector.predict(frame), synchronize)
        result = {
            "model": "yolov8s-worldv2",
            "weights_sha256": hashlib.sha256(config.weights.read_bytes()).hexdigest(),
            "image_size": config.image_size,
            "confidence_threshold": config.confidence,
            "requested_classes": classes,
            "load_ms": load_ms,
            "cache_build_ms": cache_ms,
            "first_inference_ms": first_ms,
            "warm_inference": measure(
                lambda: detector.predict(frame), repetitions, synchronize
            ),
            "cached_switch": measure(
                lambda: detector.activate_cached_classes(classes),
                repetitions,
                synchronize,
            ),
            "first_frame_detections": [
                {"class": names[int(box.cls[0])], "confidence": float(box.conf[0])}
                for box in boxes
            ],
            "device": detector.device,
            "device_name": detector.device_name,
        }
        if compare_cache:
            # First baseline call may download/load CLIP; exclude it from repeated switching.
            _, first_switch_ms = timed(
                lambda: detector.set_classes(classes), synchronize
            )
            result["text_encoder_initialization_and_first_switch_ms"] = first_switch_ms
            cached, uncached = [], []
            for _ in range(repetitions):
                cached.append(
                    timed(
                        lambda: detector.activate_cached_classes(classes), synchronize
                    )[1]
                )
                uncached.append(
                    timed(lambda: detector.set_classes(classes), synchronize)[1]
                )
            result["cache_comparison"] = {
                "ordered_classes": classes,
                "cached": summary(cached),
                "reencode": summary(uncached),
                "order": "paired cached then reencode, same loaded model",
                "scope": "Target switching only; checkpoint embeddings versus text reencoding, not an accuracy comparison",
            }
        return result
    finally:
        detector.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--vision", action="store_true")
    parser.add_argument("--compare-cache", action="store_true")
    parser.add_argument(
        "--image", type=Path, help="Local image; omitted means a black synthetic frame"
    )
    parser.add_argument("--repetitions", type=int, default=20)
    args = parser.parse_args()
    if args.repetitions < 1 or (args.compare_cache and not args.vision):
        parser.error("Positive repetitions required; --compare-cache requires --vision")
    app = QApplication.instance() or QApplication([])
    frame = (
        cv2.imread(str(args.image))
        if args.image
        else np.zeros((480, 640, 3), dtype=np.uint8)
    )
    if frame is None:
        parser.error("Could not read the input image")
    report = {
        "schema": 1,
        "environment": environment(),
        "input": {
            "name": args.image.name if args.image else "synthetic-black",
            "shape": list(frame.shape),
            "pixel_sha256": hashlib.sha256(frame.tobytes()).hexdigest(),
            "kind": "static image" if args.image else "synthetic",
        },
        "limitations": "No live camera/audio, full app FPS or detection accuracy dataset is measured.",
    }
    with ObjectCommandParser() as commands:
        report["parser"] = measure(
            lambda: commands.extract("사람과 자전거를 찾아줘"), 1000
        )
    report["frame_conversion"] = measure(lambda: frame_to_qimage(frame), 1000)
    report["command_backlog"] = command_backlog()
    if args.vision:
        report["vision"] = vision_measurements(
            frame, args.repetitions, args.compare_cache
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"Saved benchmark report: {args.output}")
    app.quit()


if __name__ == "__main__":
    main()
