"""生成界面预览图（开发用，不随程序发布）。"""

from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtCore import QSettings, QTimer
from PyQt6.QtWidgets import QApplication

from netpad.mainwindow import MainWindow

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(ROOT), "preview")


def main() -> int:
    os.makedirs(OUT, exist_ok=True)
    QSettings("NetPad", "NetPad").clear()
    app = QApplication([])

    samples = [
        os.path.join(ROOT, "samples", name)
        for name in (
            "cisco-core.cfg",
            "huawei-core.cfg",
            "h3c-access.cfg",
            "backup.py",
            "inventory.yaml",
            "rotate.sh",
        )
    ]
    window = MainWindow(samples)
    window.settings["theme"] = "light"
    window.apply_theme("light", persist=False)
    window.resize(1360, 860)
    window.show()

    def shot_light() -> None:
        window.tabs.setCurrentIndex(0)
        ed = window.current_editor()
        ed.set_rect_selection(12, 10, 14, 30)
        ed.setFocus()
        QTimer.singleShot(350, lambda: (window.grab().save(os.path.join(OUT, "netpad-light.png")),
                                        shot_dark()))

    def shot_dark() -> None:
        window.apply_theme("dark", persist=False)
        window.tabs.setCurrentIndex(1)
        ed = window.current_editor()
        ed.set_rect_selection(8, 2, 11, 24)
        window.find_panel.setVisible(True)
        window.find_panel.find_edit.setText("port")
        window.find_panel.chk_case.setChecked(False)
        window.find_panel.count_matches()
        QTimer.singleShot(450, lambda: (window.grab().save(os.path.join(OUT, "netpad-dark.png")),
                                        app.quit()))

    QTimer.singleShot(600, shot_light)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
