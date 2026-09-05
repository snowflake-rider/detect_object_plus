"""Check selected macOS camera/microphone input without saving captured media."""

import argparse
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
import sounddevice as sd

from odia.devices import Camera
from odia.devices.audio import default_input_device_id


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--camera", type=int, help="Device index; default is first discovered camera"
    )
    parser.add_argument(
        "--microphone", type=int, help="Device index; default is system microphone"
    )
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "scope": "Input availability only; does not prove recognition accuracy",
        "camera": {},
        "microphone": {},
    }
    try:
        cameras = Camera.list_devices()
        camera = next(
            (
                item
                for item in cameras
                if args.camera is None or item.index == args.camera
            ),
            None,
        )
        if camera is None:
            raise RuntimeError("Selected camera was not discovered")
        capture = cv2.VideoCapture(camera.index, camera.backend)
        try:
            report["camera"] = {
                "index": camera.index,
                "name": camera.name,
                "opened": capture.isOpened(),
                "frames_read": 0,
            }
            if not capture.isOpened():
                raise RuntimeError("Camera could not be opened")
            for _ in range(3):
                success, frame = capture.read()
                if success and frame is not None:
                    report["camera"]["frames_read"] += 1
                    report["camera"]["shape"] = list(frame.shape)
        finally:
            capture.release()
    except Exception as error:
        report["camera"]["error"] = str(error)
    try:
        index = (
            args.microphone
            if args.microphone is not None
            else default_input_device_id()
        )
        samples = sd.rec(
            16000,
            samplerate=16000,
            channels=1,
            dtype="float32",
            device=index,
            blocking=True,
        )
        report["microphone"] = {
            "index": index,
            "seconds": 1,
            "sample_rate": 16000,
            "peak_amplitude": float(np.max(np.abs(samples))),
            "rms_amplitude": float(np.sqrt(np.mean(samples**2))),
        }
    except Exception as error:
        report["microphone"]["error"] = str(error)
    passed = (
        report["camera"].get("frames_read", 0) > 0
        and report["microphone"].get("peak_amplitude", 0) >= 0.001
    )
    report["status"] = "input_received" if passed else "needs_hardware_validation"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
