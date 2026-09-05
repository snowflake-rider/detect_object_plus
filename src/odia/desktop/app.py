"""Single-window setup and runtime ownership for ODIA."""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget

from ..devices.context import Context
from .runtime_window import RuntimeWindow
from .settings import SettingsPanel


class ApplicationWindow(QMainWindow):
    """Keep setup and detection in one window and release workers before reuse."""

    def __init__(
        self,
        *,
        settings_panel: SettingsPanel | None = None,
        runtime_factory: Callable[..., RuntimeWindow] = RuntimeWindow,
        demo: bool = False,
    ) -> None:
        super().__init__()
        self.setWindowTitle("ODIA")
        self.setStyleSheet(RuntimeWindow._stylesheet())
        self.resize(1280, 800)
        self.setMinimumSize(900, 620)
        self._runtime_factory = runtime_factory
        self.runtime: RuntimeWindow | None = None
        self._closing = False
        self._stopping = False
        self.pages = QStackedWidget()
        self.setCentralWidget(self.pages)
        self.settings_panel = (
            settings_panel if settings_panel is not None else SettingsPanel()
        )
        self.pages.addWidget(self.settings_panel)
        self.settings_panel.start_requested.connect(self.start_session)
        self._close_timer = QTimer(self)
        self._close_timer.setInterval(50)
        self._close_timer.timeout.connect(self._finish_close)
        if demo:
            self.start_session(None)
        else:
            QTimer.singleShot(0, self.settings_panel.refresh)

    def start_session(self, context: Context | None) -> None:
        """Start one runtime, reporting synchronous construction failures."""
        if self.runtime is not None or self._closing:
            return
        try:
            runtime = self._runtime_factory(context=context)
        except Exception as error:
            self.settings_panel.status.setText(
                f"Could not start: {error}. Correct the settings and try again."
            )
            return
        runtime.setWindowFlags(Qt.WindowType.Widget)
        self.runtime = runtime
        self.pages.addWidget(runtime)
        self.pages.setCurrentWidget(runtime)
        runtime.reconfigure_requested.connect(self.show_settings)
        runtime.quit_requested.connect(self.close)
        runtime.shutdown_complete.connect(self._runtime_stopped)

    def show_settings(self) -> None:
        """Return to settings only after the runtime releases its workers."""
        if self.runtime is None or self._stopping:
            return
        self._stopping = True
        self.runtime.request_stop()

    def _runtime_stopped(self) -> None:
        runtime = self.runtime
        if runtime is None:
            return
        self.pages.removeWidget(runtime)
        runtime.deleteLater()
        self.runtime = None
        self._stopping = False
        if self._closing:
            self._finish_close()
        else:
            self.pages.setCurrentWidget(self.settings_panel)
            self.settings_panel.refresh()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.runtime is None and not self.settings_panel.busy:
            self._close_timer.stop()
            event.accept()
            return
        event.ignore()
        self._closing = True
        self.settings_panel.setEnabled(False)
        self.settings_panel.status.setText("Finishing device discovery before closing…")
        self._close_timer.start()
        if self.runtime is not None:
            self.runtime.request_stop()

    def _finish_close(self) -> None:
        if self.runtime is None and not self.settings_panel.busy:
            self._close_timer.stop()
            QTimer.singleShot(0, self.close)


def run_desktop_app(
    context: Context | None = None,
    arguments: Sequence[str] | None = None,
    *,
    demo: bool = False,
) -> int:
    application = QApplication.instance() or QApplication(
        list(sys.argv if arguments is None else arguments)
    )
    application.setOrganizationName("ODIA")
    application.setApplicationName("ODIA")
    window = ApplicationWindow(demo=demo)
    if context is not None:
        window.start_session(context)
    window.show()
    return application.exec()
