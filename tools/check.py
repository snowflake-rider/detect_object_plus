"""Run identical formatting and lint gates locally and in CI."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("src", "tests", "bootstrap/tools", "benchmarks", "experiments", "tools")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fix", action="store_true", help="Apply formatting before lint"
    )
    arguments = parser.parse_args()
    commands = [
        ["isort", *([] if arguments.fix else ["--check-only"]), *SOURCES],
        ["black", *([] if arguments.fix else ["--check"]), *SOURCES],
        ["pyflakes", *SOURCES],
    ]
    for command in commands:
        result = subprocess.run([sys.executable, "-m", *command], cwd=ROOT, check=False)
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
