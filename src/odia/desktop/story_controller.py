"""Coordinate optional crop selection and Story generation for one session."""

from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QObject, QSignalBlocker, QSize, Qt, Signal, Slot
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QListWidgetItem

from ..story.generator import StoryGenerator, StoryResult
from ..story.session import CropEvent, SessionRecorder
from ..story.worker import StoryWorker
from .runtime_view import RuntimeView


class StoryController(QObject):
    """Retain the generation worker until its finished signal is handled."""

    idle = Signal()

    def __init__(
        self,
        view: RuntimeView,
        recorder: SessionRecorder,
        generator: StoryGenerator,
        *,
        parent: QObject,
    ) -> None:
        super().__init__(parent)
        self.view = view
        self._session_recorder = recorder
        self._story_generator = generator
        self._story_worker: StoryWorker | None = None
        self._stopping = False
        self._pending_instruction: tuple[str, tuple[str, ...]] | None = None
        view.crop_clicked.connect(self._show_crop)
        view.crop_changed.connect(self._crop_selection_changed)
        view.remove_crop_requested.connect(self._remove_selected_crop)
        view.story_requested.connect(self._generate_story)

    @property
    def busy(self) -> bool:
        """Include completed work whose queued finished callback is pending."""
        return self._story_worker is not None

    def request_stop(self) -> None:
        """Reject new work and let an existing external request finish."""
        self._stopping = True
        if self.busy:
            self.view.story_output.setText("Finishing Story request before closing…")

    def record_instruction(self, text: str, classes: tuple[str, ...]) -> None:
        """Keep the generator input frozen, retaining the newest later instruction."""
        if self._stopping:
            return
        if self.busy:
            self._pending_instruction = (text, classes)
        else:
            self._session_recorder.record_instruction(text, classes)

    @Slot(QImage, object)
    def record_story_frame(self, image: QImage, detections: object) -> None:
        """Save matching YOLO box crops from the unannotated camera frame."""
        if self._stopping or self.busy:
            return
        try:
            events = self._session_recorder.record_detection(image, detections)
        except (OSError, TypeError, ValueError) as error:
            self.view.story_output.setText(f"Could not save object crop: {error}")
            return

        for event in events:
            self._add_crop(event)

    def _add_crop(self, event: CropEvent) -> None:
        crop_path = self._session_recorder.session_dir / event.crop
        object_summary = " · ".join(
            f"{found.class_name.upper()} {found.confidence:.0%}"
            for found in event.objects
        )
        captured_at = datetime.fromisoformat(event.timestamp).astimezone(timezone.utc)
        details = f"{object_summary}\n{captured_at:%Y-%m-%d %H:%M:%S UTC}"

        thumbnail = QPixmap(str(crop_path)).scaled(
            QSize(104, 64),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        item = QListWidgetItem(QIcon(thumbnail), object_summary)
        item.setData(Qt.ItemDataRole.UserRole, str(crop_path))
        item.setData(Qt.ItemDataRole.UserRole + 1, details)
        item.setCheckState(Qt.CheckState.Checked)
        item.setToolTip(details)
        gallery = self.view.crop_gallery
        blocker = QSignalBlocker(gallery)
        gallery.addItem(item)
        del blocker
        self._refresh_crop_queue_status()

    @Slot(object)
    def _show_crop(self, item: QListWidgetItem) -> None:
        crop_path = item.data(Qt.ItemDataRole.UserRole)
        preview = self.view.crop_preview
        pixmap = QPixmap(crop_path)
        preview.setText("")
        preview.setPixmap(
            pixmap.scaled(
                preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.view.crop_details.setText(item.data(Qt.ItemDataRole.UserRole + 1))
        self.view.remove_crop.setEnabled(True)

    @Slot(object)
    def _crop_selection_changed(self, item: QListWidgetItem) -> None:
        if self._stopping or self.busy:
            return
        crop_path = Path(item.data(Qt.ItemDataRole.UserRole))
        try:
            self._session_recorder.set_crop_selected(
                crop_path,
                item.checkState() == Qt.CheckState.Checked,
            )
        except (OSError, ValueError) as error:
            self.view.story_output.setText(
                f"Could not update Story crop queue: {error}"
            )
        self._refresh_crop_queue_status()

    def _remove_selected_crop(self) -> None:
        if self._stopping or self.busy:
            return
        gallery = self.view.crop_gallery
        item = gallery.currentItem()
        if item is None:
            return
        crop_path = Path(item.data(Qt.ItemDataRole.UserRole))
        try:
            self._session_recorder.remove_crop(crop_path)
        except (OSError, ValueError) as error:
            self.view.story_output.setText(f"Could not remove object crop: {error}")
            return

        row = gallery.row(item)
        gallery.takeItem(row)
        self.view.crop_preview.setPixmap(QPixmap())
        self.view.crop_preview.setText("No object crop selected")
        self.view.crop_details.setText("No object crop selected")
        self.view.remove_crop.setEnabled(False)
        self._refresh_crop_queue_status()

    def _refresh_crop_queue_status(self) -> None:
        gallery = self.view.crop_gallery
        selected = sum(
            gallery.item(index).checkState() == Qt.CheckState.Checked
            for index in range(gallery.count())
        )
        self.view.crop_queue_status.setText(
            f"{selected} of {gallery.count()} crops queued for Codex"
        )

    def _generate_story(self) -> None:
        story_output = self.view.story_output
        story_button = self.view.generate_story
        if not self._session_recorder.selected_crop_paths:
            story_output.setText(
                "Select at least one object crop before generating a Story."
            )
            return
        if self._stopping or self.busy:
            return

        story_button.setEnabled(False)
        story_output.setText("Writing a story with Codex…")
        self.view.crop_gallery.setEnabled(False)
        self.view.remove_crop.setEnabled(False)
        worker = StoryWorker(
            self._story_generator,
            self._session_recorder.session_dir,
            parent=self,
        )
        self._story_worker = worker
        worker.completed.connect(self._show_story)
        worker.failed.connect(self._show_story_error)
        worker.finished.connect(self._story_worker_finished)
        worker.start()

    @Slot(object)
    def _show_story(self, result: StoryResult) -> None:
        self.view.story_output.setText(f"{result.title}\n{result.story}")
        story_image = self.view.story_image
        pixmap = QPixmap(str(result.representative_image))
        story_image.setText("")
        story_image.setPixmap(
            pixmap.scaled(
                story_image.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    @Slot(str)
    def _show_story_error(self, message: str) -> None:
        self.view.story_output.setText(f"Story generation failed: {message}")

    @Slot()
    def _story_worker_finished(self) -> None:
        gallery = self.view.crop_gallery
        gallery.setEnabled(True)
        self.view.remove_crop.setEnabled(gallery.currentItem() is not None)
        if self._story_worker is not None:
            self._story_worker.deleteLater()
        self._story_worker = None
        pending = self._pending_instruction
        self._pending_instruction = None
        if pending is not None and not self._stopping:
            try:
                self.record_instruction(*pending)
            except OSError as error:
                self.view.story_output.setText(
                    f"Could not save deferred command: {error}"
                )
        self.view.generate_story.setEnabled(not self._stopping)
        self.idle.emit()
