"""Launch ODIA's single desktop application."""

from __future__ import annotations

import argparse
import logging


def main(argv: list[str] | None = None) -> int:
    """Open settings directly; simulation is an explicit hardware-free option."""
    parser = argparse.ArgumentParser(
        description="ODIA voice-controlled object detection"
    )
    parser.add_argument(
        "--demo", action="store_true", help="Use synthetic video without devices"
    )
    parser.add_argument(
        "--debug", action="store_true", help="Enable diagnostic logging"
    )
    arguments = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if arguments.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    from .desktop.app import run_desktop_app

    return run_desktop_app(demo=arguments.demo, arguments=[])


if __name__ == "__main__":
    raise SystemExit(main())
