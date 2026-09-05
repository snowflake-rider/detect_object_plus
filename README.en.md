# ODIA

Local, voice-controlled object detection with YOLO-World and Whisper.
One PySide6 application handles setup, detection, stopping and reconfiguration.
**macOS is the current supported development and CI target.**

[한국어](README.md) · [Setup](docs/setup.md) · [Architecture](docs/development/architecture.md) · [Verification](docs/development/verification.md)

## Run

```bash
git clone https://github.com/snowflake-rider/detect_object_plus.git odia
cd odia
uv sync --locked
uv run python -m bootstrap.tools.download_models
uv run detect_obj
```

Requires Python 3.11. Choose a camera and models in the app. Microphone input is
optional; use typed commands with the microphone set to Off. Press Mic Resume to
load Whisper and listen. Initial model downloads require internet access.
`uv run detect_obj --demo` provides synthetic video without opening devices or running AI.

Settings remembers selections and reconciles camera identity with connected devices.
A missing saved camera requires a new selection. Use Settings from the runtime to
stop the current session and reconfigure in the same window.

## Command contract

Supported Korean/English object names come from the dictionaries in `src/odia/speech/`.
Try `사람과 자전거를 찾아줘` or `person and bicycle`. The application switches between
supported classes; it does not interpret unrestricted natural language. Negative or
exclusion commands are rejected without changing current targets. Unknown names
produce no match instead of matching arbitrary substrings.

## Optional features and data

Object crops and events are stored in `~/.odia/story_sessions/`, and YOLO weights in
`~/.odia/models/`. Override the root with `ODIA_DATA_DIR`. Qt stores UI preferences
in the current user's platform settings store. Core speech and vision inference run
locally after model downloads. Optional Story generation passes selected images and
events to authenticated Codex CLI; running that CLI locally does not imply offline
model processing. See [Story](docs/session-story-prototype.md).

Distributed coordinator/worker commands remain available. Old TUI and default
Classic routing were retired. Historical learning notes are marked in `docs/archive/`.

## Checks

```bash
uv run black --check src tests bootstrap/tools benchmarks experiments
uv run pyflakes src tests bootstrap/tools benchmarks experiments
QT_QPA_PLATFORM=offscreen uv run python -m unittest discover -v
uv build
```

See the verification report for automated checks versus real hardware evidence.
