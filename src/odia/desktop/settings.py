"""Device discovery and persistent setup within the desktop application."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

from cv2_enumerate_cameras.camera_info import CameraInfo
from PySide6.QtCore import QObject, QSettings, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..devices import AudioInput, Camera, Context, Environment
from ..devices.audio import AudioInputInfo
from ..models.catalog import ModelSelection, list_model_options


@dataclass(frozen=True)
class DeviceSnapshot:
    cameras: tuple[CameraInfo, ...]
    microphones: tuple[AudioInputInfo, ...]
    errors: tuple[str, ...] = ()


def discover_devices() -> DeviceSnapshot:
    """A failed audio query must not prevent text-controlled camera use."""
    results = []
    errors = []
    for label, query in (
        ("Camera", Camera.list_devices),
        ("Microphone", AudioInput.list_devices),
    ):
        try:
            results.append(tuple(query()))
        except Exception as error:
            results.append(())
            errors.append(f"{label}: {error}")
    return DeviceSnapshot(*results, tuple(errors))


def camera_identity(info: CameraInfo) -> str:
    """Avoid persisting a camera index that can refer to another device next run."""
    return json.dumps(
        [str(getattr(info, "path", "") or info.name), int(info.backend)],
        ensure_ascii=False,
    )


class DiscoveryWorker(QThread):
    discovered = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        discover: Callable[[], DeviceSnapshot] = discover_devices,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._discover = discover

    def run(self) -> None:
        try:
            self.discovered.emit(self._discover())
        except Exception as error:
            self.failed.emit(str(error))


class SettingsPanel(QWidget):
    """Select current devices before starting a runtime; own no open streams."""

    start_requested = Signal(object)

    def __init__(
        self,
        *,
        settings: QSettings | None = None,
        discover: Callable[[], DeviceSnapshot] = discover_devices,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.settings = settings if settings is not None else QSettings("ODIA", "ODIA")
        self._discover = discover
        self.worker: DiscoveryWorker | None = None
        self._snapshot = DeviceSnapshot((), ())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 32, 40, 32)
        title = QLabel("ODIA · Set up your session")
        title.setStyleSheet("font-size: 26px; font-weight: 700")
        layout.addWidget(title)
        explanation = QLabel(
            "Choose a camera and a model. Microphone input is optional.\nYour last selections are remembered and checked against connected devices."
        )
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        form = QFormLayout()
        self.camera = QComboBox(objectName="setup-camera")
        self.microphone = QComboBox(objectName="setup-microphone")
        self.vision = QComboBox(objectName="setup-vision")
        self.voice = QComboBox(objectName="setup-voice")
        for kind, combo, key in (
            ("vision", self.vision, "vision_model"),
            ("voice", self.voice, "voice_model"),
        ):
            for option in list_model_options(kind):
                combo.addItem(option.display_name, option.id)
            saved = self.settings.value(key, "")
            index = combo.findData(saved)
            if index >= 0:
                combo.setCurrentIndex(index)
        form.addRow("Camera", self.camera)
        form.addRow("Microphone", self.microphone)
        form.addRow("Object detection", self.vision)
        form.addRow("Speech recognition", self.voice)
        layout.addLayout(form)
        self.status = QLabel("Checking connected devices…", objectName="setup-status")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addStretch()
        buttons = QHBoxLayout()
        self.refresh_button = QPushButton(
            "Refresh devices", objectName="refresh-devices"
        )
        self.start_button = QPushButton("Start detection", objectName="start-detection")
        self.start_button.setEnabled(False)
        buttons.addWidget(self.refresh_button)
        buttons.addStretch()
        buttons.addWidget(self.start_button)
        layout.addLayout(buttons)
        self.refresh_button.clicked.connect(self.refresh)
        self.start_button.clicked.connect(self.start_session)
        self.camera.currentIndexChanged.connect(self._update_start)

    @property
    def busy(self) -> bool:
        return self.worker is not None

    def refresh(self) -> None:
        """Refresh devices on a worker while preventing overlapping queries."""
        if self.busy:
            return
        self.start_button.setEnabled(False)
        self.refresh_button.setEnabled(False)
        self.camera.setEnabled(False)
        self.microphone.setEnabled(False)
        self.status.setText("Checking connected devices…")
        self.worker = DiscoveryWorker(self._discover, parent=self)
        self.worker.discovered.connect(self.apply_snapshot)
        self.worker.failed.connect(
            lambda error: self.apply_snapshot(DeviceSnapshot((), (), (error,)))
        )
        self.worker.finished.connect(self._discovery_finished)
        self.worker.start()

    def _discovery_finished(self) -> None:
        self.worker.deleteLater()
        self.worker = None
        self.refresh_button.setEnabled(True)
        self.camera.setEnabled(True)
        self.microphone.setEnabled(True)
        self._update_start()

    def apply_snapshot(self, snapshot: DeviceSnapshot) -> None:
        """Reconcile persisted selections with the current device inventory."""
        self._snapshot = snapshot
        self.camera.clear()
        saved_camera = self.settings.value("camera", "")
        selected = -1
        for index, info in enumerate(snapshot.cameras):
            self.camera.addItem(f"{info.name} · {info.index}", info)
            if camera_identity(info) == saved_camera:
                selected = index
        if saved_camera:
            self.camera.setCurrentIndex(selected)
        self.microphone.clear()
        self.microphone.addItem("Off · use typed commands", None)
        saved_mic = self.settings.value("microphone", "")
        found_mic = not saved_mic
        for info in snapshot.microphones:
            self.microphone.addItem(info.name, info)
            if info.name == saved_mic:
                self.microphone.setCurrentIndex(self.microphone.count() - 1)
                found_mic = True
        messages = list(snapshot.errors)
        if not snapshot.cameras:
            messages.append(
                "No camera found. Connect a camera, check permissions, then refresh."
            )
        elif saved_camera and selected < 0:
            messages.append(
                "The saved camera is unavailable. Select a connected camera."
            )
        else:
            messages.append("Ready. Start detection when you are ready.")
        if not found_mic:
            messages.append(
                "The saved microphone is unavailable; typed commands remain available."
            )
        self.status.setText("\n".join(messages))
        self._update_start()

    def _update_start(self, *_: object) -> None:
        self.start_button.setEnabled(
            not self.busy and self.camera.currentData() is not None
        )

    def start_session(self) -> None:
        """Persist valid selections and emit a runtime context."""
        camera = self.camera.currentData()
        if camera is None or self.busy:
            return
        microphone = self.microphone.currentData()
        context = Context(
            Environment.detect(),
            Camera(camera),
            AudioInput(microphone) if microphone is not None else None,
            models=ModelSelection(self.vision.currentData(), self.voice.currentData()),
        )
        self.settings.setValue("camera", camera_identity(camera))
        self.settings.setValue("microphone", microphone.name if microphone else "")
        self.settings.setValue("vision_model", context.models.vision_id)
        self.settings.setValue("voice_model", context.models.voice_id)
        self.settings.sync()
        if self.settings.status() != QSettings.Status.NoError:
            self.status.setText(
                "Settings could not be saved. This session can still run."
            )
        self.start_requested.emit(context)
