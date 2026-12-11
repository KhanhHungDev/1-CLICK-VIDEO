"""Entry point for 1 CLICK VIDEO Studio (standalone PySide6 Desktop app)."""

from __future__ import annotations

import os
import sys

# Fix pythonw.exe (no console): sys.stdout / sys.stderr are None, which crashes
# tqdm / huggingface_hub / VieNeu-TTS with "'NoneType' object has no attribute 'write'".
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from PySide6.QtWidgets import QApplication

from app.config import APP_NAME, ensure_directories
from app.core.database import Database
from app.core.logger import get_logger
from app.ui.main_window import StudioMainWindow


def main() -> int:
    ensure_directories()
    logger = get_logger("main")
    logger.info("Khởi động %s...", APP_NAME)

    db = Database()
    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName(APP_NAME)

    window = StudioMainWindow(db)
    try:
        from app.services.controller import StudioController

        controller = StudioController(db, window.state)
        window.bind_controller(controller)
    except ImportError:
        logger.info("Chạy ở chế độ giao diện (chưa nạp StudioController).")

    window.show()
    return qt_app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
