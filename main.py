"""NetPad 启动入口。"""

from __future__ import annotations

import os
import sys

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from netpad import __version__
from netpad.mainwindow import MainWindow


def resource_path(*parts: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def main() -> int:
    app = QApplication(sys.argv)
    if os.environ.get("NETPAD_RESET"):
        from PyQt6.QtCore import QSettings

        QSettings("NetPad", "NetPad").clear()
    app.setApplicationName("NetPad")
    app.setApplicationDisplayName("NetPad")
    app.setOrganizationName("NetPad")
    app.setApplicationVersion(__version__)

    icon_path = resource_path("assets", "netpad.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    files = [arg for arg in sys.argv[1:] if not arg.startswith("-") and os.path.exists(arg)]
    window = MainWindow(files)
    window.show()

    shot_path = os.environ.get("NETPAD_SCREENSHOT")
    if shot_path:
        from PyQt6.QtCore import QTimer

        def capture() -> None:
            window.grab().save(shot_path)
            app.quit()

        QTimer.singleShot(1500, capture)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
