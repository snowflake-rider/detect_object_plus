"""Separate installed resources from writable application data."""

import os
from pathlib import Path


def data_directory() -> Path:
    """Use one configurable writable location for weights and session artifacts."""
    return (
        Path(os.environ.get("ODIA_DATA_DIR", str(Path.home() / ".odia")))
        .expanduser()
        .resolve()
    )
