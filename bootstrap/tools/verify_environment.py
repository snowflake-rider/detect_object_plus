"""Verify that ODIA's Python environment and repository resources are ready."""

from __future__ import annotations

import importlib.util
import platform
import sys
from pathlib import Path

REQUIRED_MODULES = (
    "odia",
    "cv2",
    "cv2_enumerate_cameras",
    "numpy",
    "PySide6",
    "sounddevice",
    "torch",
    "ultralytics",
    "whisper",
)


def main() -> int:
    """Print verification failures and return a shell-friendly status code."""
    errors: list[str] = []

    if sys.version_info[:2] != (3, 11):
        errors.append(f"Python 3.11 is required; found {sys.version.split()[0]}.")

    missing_modules = [
        module
        for module in REQUIRED_MODULES
        if importlib.util.find_spec(module) is None
    ]
    if missing_modules:
        errors.append(f"Missing Python modules: {', '.join(missing_modules)}")

    project_root = Path(__file__).resolve().parents[2]

    required_files = [
        project_root / "src" / "odia" / "resources" / "models.toml",
    ]

    try:
        from odia.models.model_config import (
            configured_yolo_world_weights_path,
        )

        required_files.append(configured_yolo_world_weights_path())
    except (ImportError, OSError, TypeError, ValueError) as error:
        errors.append(f"Unable to resolve configured model artifacts: {error}")

    missing_files = [str(path) for path in required_files if not path.is_file()]
    if missing_files:
        errors.append(f"Missing required files: {', '.join(missing_files)}")

    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1

    print(f"Python: {sys.version.split()[0]}")
    print(f"Platform: {platform.system()} {platform.machine()}")
    print(f"Project package: {importlib.util.find_spec('odia').origin}")
    print("Environment verification passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
