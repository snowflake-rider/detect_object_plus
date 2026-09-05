"""Measure deterministic command parsing and RGB frame conversion locally.

Run ``QT_QPA_PLATFORM=offscreen uv run python -m benchmarks.pipeline``.
These synthetic timings do not measure camera throughput or model accuracy.
"""

from collections.abc import Callable
import json
import statistics
import time

import numpy as np
from PySide6.QtWidgets import QApplication

from odia.desktop.frame_image import frame_to_qimage
from odia.speech.commands import ObjectCommandParser


def measure(operation: Callable[[], object], iterations: int = 1000) -> dict:
    """Report median and p95 milliseconds after 30 warmup calls."""
    for _ in range(30):
        operation()
    samples = []
    for _ in range(iterations):
        started = time.perf_counter()
        operation()
        samples.append((time.perf_counter() - started) * 1000)
    return {
        "iterations": iterations,
        "median_ms": statistics.median(samples),
        "p95_ms": sorted(samples)[int(iterations * 0.95)],
    }


def main() -> None:
    application = QApplication.instance() or QApplication([])
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    with ObjectCommandParser() as parser:
        results = {
            "parser": measure(lambda: parser.extract("사람과 자전거를 찾아줘")),
            "frame_conversion": measure(lambda: frame_to_qimage(frame)),
        }
    print(json.dumps(results, indent=2))
    application.quit()


if __name__ == "__main__":
    main()
