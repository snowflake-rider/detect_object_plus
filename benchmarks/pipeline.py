"""Measure deterministic command parsing and RGB frame conversion locally.

Run ``QT_QPA_PLATFORM=offscreen uv run python -m benchmarks.pipeline``.
These synthetic timings do not measure camera throughput or model accuracy.
"""

import json

import numpy as np
from PySide6.QtWidgets import QApplication

from benchmarks.evaluate import measure
from odia.desktop.frame_image import frame_to_qimage
from odia.speech.commands import ObjectCommandParser


def main() -> None:
    application = QApplication.instance() or QApplication([])
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    with ObjectCommandParser() as parser:
        results = {
            "parser": measure(
                lambda: parser.extract("사람과 자전거를 찾아줘"), 1000, warmup=30
            ),
            "frame_conversion": measure(
                lambda: frame_to_qimage(frame), 1000, warmup=30
            ),
        }
    print(json.dumps(results, indent=2))
    application.quit()


if __name__ == "__main__":
    main()
