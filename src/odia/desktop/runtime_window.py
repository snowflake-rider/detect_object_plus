"""Compose runtime presentation, local inference and the optional Story extension."""

from PySide6.QtCore import Qt, QTimer, Signal, Slot
from PySide6.QtGui import QCloseEvent, QImage, QPixmap, QResizeEvent
from PySide6.QtWidgets import QMainWindow

from ..devices.context import Context
from ..paths import data_directory
from ..story.generator import StoryGenerator, create_story_generator
from ..story.session import SessionRecorder
from .runtime_session import RuntimeSession, VideoStream
from .runtime_view import RuntimeView
from .story_controller import StoryController


class RuntimeWindow(QMainWindow):
    """Connect user intent to controllers and aggregate their shutdown barrier."""

    command_submitted = Signal(str)
    quit_requested = Signal()
    reconfigure_requested = Signal()
    shutdown_complete = Signal()

    def __init__(
        self,
        context: Context | None = None,
        video_stream: VideoStream | None = None,
        session_recorder: SessionRecorder | None = None,
        story_generator: StoryGenerator | None = None,
    ) -> None:
        super().__init__()
        self._shutdown_done = False
        self._close_pending = False
        self._current_frame: QImage | None = None
        self._last_queued_classes: tuple[str, ...] = ()
        self.session = RuntimeSession(context, video_stream=video_stream, parent=self)
        try:
            self.view = RuntimeView(
                context, has_microphone=self.session.voice is not None
            )
            self.story = StoryController(
                self.view,
                session_recorder
                or SessionRecorder(data_directory() / "story_sessions"),
                story_generator or create_story_generator(),
                parent=self,
            )
            self.setWindowTitle("ODIA Live")
            self.resize(1280, 800)
            self.setMinimumSize(900, 620)
            self.setCentralWidget(self.view)
            self.setStyleSheet(self._stylesheet())
            self._connect_events()
        except Exception:
            self.session.request_stop()
            raise
        self.session.video.start()
        QTimer.singleShot(0, self._refresh_video_panel)

    @property
    def video_stream(self) -> VideoStream:
        """Return the preview source for callers that inject a simulated stream."""
        return self.session.video

    def _connect_events(self) -> None:
        self.view.command_requested.connect(self._submit_command)
        self.view.preview_requested.connect(self._toggle_preview)
        self.view.whisper_requested.connect(self._toggle_whisper)
        self.view.reconfigure_requested.connect(self.reconfigure_requested.emit)
        self.view.quit_requested.connect(self._request_quit)
        video = self.session.video
        video.frame_ready.connect(self.display_frame)
        video.error.connect(self.show_video_error)
        video.model_status.connect(self.show_model_status)
        video.detections_ready.connect(self.show_detections)
        video.keyword_queue_changed.connect(self.show_keyword_queue)
        video.active_classes_changed.connect(self.show_active_classes)
        video.detection_frame_ready.connect(self.story.record_story_frame)
        if hasattr(video, "finished"):
            video.finished.connect(self._camera_finished)
        voice = self.session.voice
        if voice is not None:
            voice.status_changed.connect(self.show_whisper_status)
            voice.transcript_ready.connect(self.receive_transcript)
            voice.error.connect(self.show_whisper_error)
            voice.finished.connect(self._whisper_finished)
        self.session.stopped.connect(self._finish_shutdown)
        self.story.idle.connect(self._finish_shutdown)

    def _submit_command(self) -> None:
        command_input = self.view.command_input
        command = command_input.text().strip()
        if not command:
            return

        self._apply_instruction(command, source="Typed")
        command_input.clear()
        self.command_submitted.emit(command)

    def _apply_instruction(self, text: str, *, source: str) -> None:
        """Parse typed or spoken text and switch YOLO to matching classes."""
        if self.session.stopping:
            return
        self.view.transcript.setText(f"{source}: {text}")
        try:
            classes = self.session.parse(text)
        except (RuntimeError, ValueError) as error:
            self._show_queue_message(
                f"Could not parse instruction: {error}",
            )
            return

        if not classes:
            self._show_queue_message("No supported keywords found")
            return

        try:
            self.story.record_instruction(text, classes)
        except OSError as error:
            self._show_queue_message(f"Could not save command: {error}")
            return
        self.session.video.set_classes(classes)

    def _show_queue_message(self, message: str) -> None:
        """Show instruction feedback without replacing active targets."""
        self.view.keyword_queue_count.setText("0 keywords")
        self.view.keyword_queue_summary.setText(message)

    @Slot(object)
    def show_keyword_queue(self, _classes: object) -> None:
        """Show the keyword batch currently waiting for the camera worker."""
        if self.session.stopping:
            return
        event_classes = tuple(_classes) if _classes else ()
        if event_classes:
            self._last_queued_classes = event_classes

        pending_classes = self.session.video.pending_classes
        queued_classes = tuple(pending_classes) if pending_classes else ()
        count = len(queued_classes)
        noun = "keyword" if count == 1 else "keywords"
        self.view.keyword_queue_count.setText(f"{count} {noun}")
        if queued_classes:
            summary = " · ".join(queued_classes)
        elif self._last_queued_classes:
            summary = "Empty — sent to targets: " + " · ".join(
                self._last_queued_classes
            )
        else:
            summary = "Empty — waiting for an instruction"
        self.view.keyword_queue_summary.setText(summary)

    @Slot(object)
    def show_active_classes(self, classes: object) -> None:
        """Show the keyword classes currently active in YOLO."""
        if self.session.stopping:
            return
        active_classes = tuple(classes) if classes else ()
        if active_classes:
            self.view.target_summary.setText(" · ".join(active_classes))

    @Slot(str)
    def receive_transcript(self, transcript: str) -> None:
        """Route recognized speech through the same path as typed input."""
        self._apply_instruction(transcript, source="Heard")

    def _toggle_whisper(self) -> None:
        if self.session.stopping or self.session.voice is None:
            return

        button = self.view.toggle_whisper
        if self.session.voice.is_running:
            button.setEnabled(False)
            self.session.voice.stop()
            return

        button.setText("Mic Pause")
        self.session.voice.start()

    def _toggle_preview(self) -> None:
        if self.session.stopping:
            return
        preview_button = self.view.toggle_preview
        if self.session.video.is_running:
            self.session.video.stop()
            preview_button.setEnabled(not self.session.video.is_running)
            preview_button.setText(
                "Stopping…" if self.session.video.is_running else "Camera Resume"
            )
            self.view.live_status.setText("● PAUSED")
            self.view.camera_runtime_status.setText("Paused")
            self.view.yolo_status.setText("Stopped")
            return

        self.session.video.start()
        preview_button.setText("Camera Pause")
        self.view.live_status.setText("● LIVE")
        self.view.camera_runtime_status.setText("Opening…")

    @Slot(QImage)
    def display_frame(self, image: QImage) -> None:
        """Replace the video panel with the latest available image."""
        if self.session.stopping:
            return
        self._current_frame = image
        self.view.camera_runtime_status.setText("Streaming")
        self._refresh_video_panel()

    @Slot(str)
    def show_video_error(self, message: str) -> None:
        """Keep the dashboard open and explain why previewing stopped."""
        if self.session.stopping:
            return
        self.session.video.stop()
        self._current_frame = None

        video_panel = self.view.video_panel
        video_panel.setPixmap(QPixmap())
        video_panel.setText(f"Camera preview unavailable\n{message}")
        self.view.toggle_preview.setText("Camera Resume")
        self.view.live_status.setText("● ERROR")
        self.view.camera_runtime_status.setText("Error")
        self.view.camera_runtime_status.setToolTip(message)
        self.view.yolo_status.setText("Stopped")

    @Slot(str)
    def show_model_status(self, status: str) -> None:
        """Present YOLO loading and accelerator status."""
        if self.session.stopping:
            return
        self.view.yolo_status.setText(status)

    @Slot(str)
    def show_whisper_status(self, status: str) -> None:
        """Show whether Whisper is loading, listening, stopping, or off."""
        if self.session.stopping:
            return
        self.view.whisper_status.setText(status)
        button = self.view.toggle_whisper
        if status == "Listening":
            button.setText("Mic Pause")
        elif status in {"Off", "Error"}:
            button.setText("Mic Resume")
            button.setEnabled(False)

    @Slot(str)
    def show_whisper_error(self, message: str) -> None:
        """Keep the desktop open and retain Whisper failure details."""
        if self.session.stopping:
            return
        status = self.view.whisper_status
        status.setText("Error")
        status.setToolTip(message)
        self.view.transcript.setText(message)

    @Slot()
    def _whisper_finished(self) -> None:
        button = self.view.toggle_whisper
        button.setText("Mic Resume")
        button.setEnabled(True)

    @Slot(int, str)
    def show_detections(self, count: int, summary: str) -> None:
        """Present the latest detection count and percentage labels."""
        if self.session.stopping:
            return
        noun = "object" if count == 1 else "objects"
        self.view.detection_count.setText(f"{count} {noun}")
        self.view.detection_summary.setText(summary)

    def _refresh_video_panel(self) -> None:
        if self._current_frame is None:
            return

        video_panel = self.view.video_panel
        pixmap = QPixmap.fromImage(self._current_frame)
        scaled_pixmap = pixmap.scaled(
            video_panel.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        video_panel.setText("")
        video_panel.setPixmap(scaled_pixmap)

    def _request_quit(self) -> None:
        self.quit_requested.emit()
        self.close()

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Rescale the latest frame when the window changes size."""
        super().resizeEvent(event)
        QTimer.singleShot(0, self._refresh_video_panel)

    def _camera_finished(self) -> None:
        if not self.session.stopping:
            button = self.view.toggle_preview
            button.setEnabled(True)
            button.setText("Camera Resume")

    def request_stop(self) -> None:
        """Close both controllers before releasing the composed window."""
        if self.session.stopping:
            return
        self.setEnabled(False)
        self.view.live_status.setText("Stopping…")
        self.view.yolo_status.setText("Finishing current operation…")
        self.story.request_stop()
        self.session.request_stop()

    def _finish_shutdown(self) -> None:
        if self._shutdown_done or not self.session.closed or self.story.busy:
            return
        self._shutdown_done = True
        self.shutdown_complete.emit()
        if self._close_pending:
            self.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._close_pending = True
        self.request_stop()
        if self._shutdown_done:
            event.accept()
        else:
            event.ignore()

    @staticmethod
    def _stylesheet() -> str:
        from importlib.resources import files

        return files("odia.desktop").joinpath("theme.qss").read_text(encoding="utf-8")
