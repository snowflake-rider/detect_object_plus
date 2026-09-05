"""Construct runtime widgets and expose user intent without owning workers."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..devices.context import Context
from ..models.catalog import get_model_option


class RuntimeView(QWidget):
    """Presentation widgets with explicit references and intent signals."""

    command_requested = Signal()
    preview_requested = Signal()
    whisper_requested = Signal()
    reconfigure_requested = Signal()
    quit_requested = Signal()
    crop_clicked = Signal(object)
    crop_changed = Signal(object)
    remove_crop_requested = Signal()
    story_requested = Signal()

    def __init__(self, context: Context | None, *, has_microphone: bool) -> None:
        super().__init__()
        self._context = context
        self._has_microphone = has_microphone
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._build_content())

    def _build_content(self) -> QWidget:
        content = QWidget()
        page = QVBoxLayout(content)
        page.setContentsMargins(16, 14, 16, 14)
        page.setSpacing(12)
        page.addWidget(self._build_top_rail())

        body = QHBoxLayout()
        body.setSpacing(12)
        main_column = QVBoxLayout()
        main_column.setSpacing(12)
        main_column.addWidget(self._build_video_panel(), stretch=1)
        main_column.addWidget(self._build_command_dock())
        body.addLayout(main_column, stretch=1)
        body.addWidget(self._build_crop_sidebar())
        page.addLayout(body, stretch=1)

        return content

    def _build_crop_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("object-crop-sidebar")
        sidebar.setMinimumWidth(260)
        sidebar.setMaximumWidth(320)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        heading = QLabel("STORY OBJECT CROPS")
        heading.setObjectName("status-heading")
        layout.addWidget(heading)

        queue_status = QLabel("0 crops queued for Codex")
        queue_status.setObjectName("crop-queue-status")
        self.crop_queue_status = queue_status
        layout.addWidget(queue_status)

        preview = QLabel("Click an object crop to inspect it")
        preview.setObjectName("crop-preview")
        self.crop_preview = preview
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setMinimumHeight(170)
        preview.setWordWrap(True)
        layout.addWidget(preview)

        details = QLabel("No object crop selected")
        details.setObjectName("crop-details")
        self.crop_details = details
        details.setWordWrap(True)
        layout.addWidget(details)

        gallery = QListWidget()
        gallery.setObjectName("crop-gallery")
        self.crop_gallery = gallery
        gallery.setViewMode(QListView.ViewMode.IconMode)
        gallery.setResizeMode(QListView.ResizeMode.Adjust)
        gallery.setMovement(QListView.Movement.Static)
        gallery.setIconSize(QSize(104, 64))
        gallery.setSpacing(6)
        gallery.setWordWrap(True)
        gallery.itemClicked.connect(self.crop_clicked.emit)
        gallery.itemChanged.connect(self.crop_changed.emit)
        layout.addWidget(gallery, stretch=1)

        remove_button = QPushButton("Remove crop")
        remove_button.setObjectName("remove-crop")
        self.remove_crop = remove_button
        remove_button.setEnabled(False)
        remove_button.clicked.connect(self.remove_crop_requested.emit)
        layout.addWidget(remove_button)
        return sidebar

    def _build_top_rail(self) -> QFrame:
        rail = QFrame()
        rail.setObjectName("top-rail")
        layout = QVBoxLayout(rail)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        primary_row = QHBoxLayout()
        primary_row.setSpacing(12)

        brand = QLabel("ODIA")
        brand.setObjectName("brand")
        primary_row.addWidget(brand)

        live_status = QLabel("● LIVE")
        live_status.setObjectName("live-status")
        self.live_status = live_status
        primary_row.addWidget(live_status)
        primary_row.addStretch()

        preview_button = QPushButton("Camera Pause")
        preview_button.setObjectName("toggle-preview")
        self.toggle_preview = preview_button
        preview_button.clicked.connect(self.preview_requested.emit)
        primary_row.addWidget(preview_button)

        listen_button = QPushButton("Mic Resume")
        listen_button.setObjectName("toggle-whisper")
        self.toggle_whisper = listen_button
        listen_button.setToolTip(
            "Resume or pause microphone listening. Text input remains available."
        )
        listen_button.clicked.connect(self.whisper_requested.emit)
        listen_button.setEnabled(self._has_microphone)
        primary_row.addWidget(listen_button)

        settings_button = QPushButton("Settings")
        settings_button.setObjectName("runtime-settings")
        self.runtime_settings = settings_button
        settings_button.clicked.connect(self.reconfigure_requested.emit)
        primary_row.addWidget(settings_button)

        quit_button = QPushButton("Quit")
        quit_button.setObjectName("quit-runtime")
        quit_button.clicked.connect(self.quit_requested.emit)
        primary_row.addWidget(quit_button)
        layout.addLayout(primary_row)

        if self._context is not None:
            camera = self._context.camera.info
            camera_name = f"{camera.name} · index {camera.index}"
            yolo_name = get_model_option(
                self._context.models.vision_id,
                kind="vision",
            ).name
            whisper_name = get_model_option(
                self._context.models.voice_id,
                kind="voice",
            ).name
            yolo_status = "Not started"
        else:
            camera_name = "Synthetic preview"
            yolo_name = "Simulation"
            whisper_name = "No setup context"
            yolo_status = "Simulation ready"

        dashboard = QHBoxLayout()
        dashboard.setSpacing(10)
        camera_card, self.camera_runtime_status = self._build_status_card(
            title="CAMERA",
            value=camera_name,
            value_name="camera-selection",
            status="Opening selected device…",
            status_name="camera-runtime-status",
        )
        yolo_card, self.yolo_status = self._build_status_card(
            title="YOLO VISION",
            value=yolo_name,
            value_name="yolo-model",
            status=yolo_status,
            status_name="yolo-status",
        )
        dashboard.addWidget(camera_card, stretch=1)
        dashboard.addWidget(yolo_card, stretch=1)
        dashboard.addWidget(self._build_whisper_card(whisper_name), stretch=1)
        layout.addLayout(dashboard)

        if self._context is not None:
            devices = QLabel(
                f"MIC  {self._context.audio_input.info.name if self._context.audio_input else 'Off (typed commands)'}"
            )
        else:
            devices = QLabel("MIC  Not connected")
        devices.setObjectName("audio-device-summary")
        devices.setToolTip(devices.text())
        layout.addWidget(devices)

        return rail

    def _build_status_card(
        self,
        *,
        title: str,
        value: str,
        value_name: str,
        status: str,
        status_name: str,
    ) -> tuple[QFrame, QLabel]:
        card = QFrame()
        card.setObjectName("status-card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)

        heading = QLabel(title)
        heading.setObjectName("status-heading")
        layout.addWidget(heading)

        value_label = QLabel(value)
        value_label.setObjectName(value_name)
        value_label.setToolTip(value)
        layout.addWidget(value_label)

        status_label = QLabel(status)
        status_label.setObjectName(status_name)
        layout.addWidget(status_label)
        return card, status_label

    def _build_whisper_card(self, model_name: str) -> QFrame:
        card = QFrame()
        card.setObjectName("status-card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 8, 10, 8)
        layout.setSpacing(3)

        heading = QLabel("WHISPER VOICE")
        heading.setObjectName("status-heading")
        layout.addWidget(heading)

        model = QLabel(model_name)
        model.setObjectName("whisper-model")
        model.setToolTip(model_name)
        layout.addWidget(model)

        status = QLabel("Off" if self._has_microphone else "Unavailable")
        status.setObjectName("whisper-status")
        self.whisper_status = status
        layout.addWidget(status)
        return card

    def _build_video_panel(self) -> QLabel:
        video_panel = QLabel("Camera preview will appear here")
        video_panel.setObjectName("video-panel")
        self.video_panel = video_panel
        video_panel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        video_panel.setMinimumSize(640, 360)
        video_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        return video_panel

    def _build_command_dock(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("command-dock")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(9)

        detection_row = QHBoxLayout()
        detection_heading = QLabel("DETECTIONS")
        detection_heading.setObjectName("rail-label")
        detection_row.addWidget(detection_heading)
        detection_count = QLabel("0 objects")
        detection_count.setObjectName("detection-count")
        self.detection_count = detection_count
        detection_row.addWidget(detection_count)

        detection_summary = QLabel("No objects")
        detection_summary.setObjectName("detection-summary")
        self.detection_summary = detection_summary
        detection_row.addWidget(detection_summary, stretch=1)
        layout.addLayout(detection_row)

        target_row = QHBoxLayout()
        target_heading = QLabel("TARGETS")
        target_heading.setObjectName("rail-label")
        target_row.addWidget(target_heading)
        targets = QLabel("cell phone · clock · keyboard · person")
        targets.setObjectName("target-summary")
        self.target_summary = targets
        targets.setWordWrap(True)
        target_row.addWidget(targets, stretch=1)
        layout.addLayout(target_row)

        queue_row = QHBoxLayout()
        queue_heading = QLabel("QUEUE")
        queue_heading.setObjectName("rail-label")
        queue_row.addWidget(queue_heading)

        queue_count = QLabel("0 keywords")
        queue_count.setObjectName("keyword-queue-count")
        self.keyword_queue_count = queue_count
        queue_row.addWidget(queue_count)

        queue_summary = QLabel("Empty — waiting for an instruction")
        queue_summary.setObjectName("keyword-queue-summary")
        self.keyword_queue_summary = queue_summary
        queue_summary.setWordWrap(True)
        queue_row.addWidget(queue_summary, stretch=1)
        layout.addLayout(queue_row)

        transcript_row = QHBoxLayout()
        transcript_heading = QLabel("INSTRUCTION")
        transcript_heading.setObjectName("rail-label")
        transcript_row.addWidget(transcript_heading)
        transcript = QLabel("Speak with Whisper or type below")
        transcript.setObjectName("transcript")
        self.transcript = transcript
        transcript.setWordWrap(True)
        transcript_row.addWidget(transcript, stretch=1)
        layout.addLayout(transcript_row)

        text_input_hint = QLabel(
            "TEXT INPUT  Always available — uses the same keyword path as Whisper"
        )
        text_input_hint.setObjectName("text-input-hint")
        layout.addWidget(text_input_hint)

        command_row = QHBoxLayout()
        command_input = QLineEdit()
        command_input.setObjectName("command-input")
        self.command_input = command_input
        command_input.setPlaceholderText(
            "Type keywords or an instruction: person, bicycle / 사람, 자전거"
        )
        command_input.setToolTip(
            "Text works while the microphone is off and follows the same "
            "keyword parsing path as Whisper."
        )
        command_input.returnPressed.connect(self.command_requested.emit)
        command_row.addWidget(command_input, stretch=1)

        send_button = QPushButton("Queue")
        send_button.setObjectName("send-command")
        self.send_command = send_button
        send_button.clicked.connect(self.command_requested.emit)
        command_row.addWidget(send_button)

        story_button = QPushButton("Story")
        story_button.setObjectName("generate-story")
        self.generate_story = story_button
        story_button.clicked.connect(self.story_requested.emit)
        command_row.addWidget(story_button)
        layout.addLayout(command_row)

        story_row = QHBoxLayout()
        story_image = QLabel("No story image")
        story_image.setObjectName("story-image")
        self.story_image = story_image
        story_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        story_image.setFixedSize(180, 102)
        story_row.addWidget(story_image)

        story_output = QLabel(
            "Selected object crops will become a short story for this session."
        )
        story_output.setObjectName("story-output")
        self.story_output = story_output
        story_output.setWordWrap(True)
        story_row.addWidget(story_output, stretch=1)
        layout.addLayout(story_row)

        return panel
