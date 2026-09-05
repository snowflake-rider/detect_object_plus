"""Own local inference workers and the command parser independently of widgets."""

from PySide6.QtCore import QObject, QTimer, Signal

from ..devices.context import Context
from ..speech.commands import ObjectCommandParser
from .camera_video import CameraVideoStream
from .fake_video import FakeVideoStream
from .whisper_stream import WhisperStream
from .yolo_detection import YoloDetector

VideoStream = FakeVideoStream | CameraVideoStream


class RuntimeSession(QObject):
    """Release camera, voice and parser cooperatively before emitting stopped."""

    stopped = Signal()

    def __init__(
        self,
        context: Context | None,
        *,
        video_stream: VideoStream | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.stopping = False
        self.closed = False
        self._parser = ObjectCommandParser()
        self._parser.__enter__()
        try:
            self.video = self._create_video(context, video_stream)
            self.video.setParent(self)
            self.voice = (
                WhisperStream(
                    model_id=context.models.voice_id,
                    device_id=context.audio_input.info.index,
                    parent=self,
                )
                if context is not None and context.audio_input is not None
                else None
            )
        except Exception:
            self._parser.__exit__(None, None, None)
            raise
        self._stop_timer = QTimer(self)
        self._stop_timer.setInterval(50)
        self._stop_timer.timeout.connect(self._poll_stop)

    def _create_video(
        self, context: Context | None, stream: VideoStream | None
    ) -> VideoStream:
        if stream is not None:
            return stream
        if context is None:
            return FakeVideoStream(parent=self)
        camera = context.camera.info
        return CameraVideoStream(
            index=camera.index,
            backend=camera.backend,
            name=camera.name,
            detector=YoloDetector(
                context.models.vision_id,
                supported_classes=self._parser.get_supported_yolo_classes(),
            ),
            parent=self,
        )

    def parse(self, text: str) -> tuple[str, ...]:
        """Resolve ordered unique targets; reject commands once shutdown begins."""
        if self.stopping:
            return ()
        return tuple(
            dict.fromkeys(item.yolo_class for item in self._parser.extract(text))
        )

    def request_stop(self) -> None:
        """Stop accepting commands and ask each worker to release its resources."""
        if self.stopping:
            return
        self.stopping = True
        self.video.stop()
        if self.voice is not None:
            self.voice.stop()
        self._stop_timer.start()
        self._poll_stop()

    def _poll_stop(self) -> None:
        if self.closed or self.video.is_running:
            return
        if self.voice is not None and self.voice.is_running:
            return
        self._stop_timer.stop()
        self._parser.__exit__(None, None, None)
        self.closed = True
        self.stopped.emit()
